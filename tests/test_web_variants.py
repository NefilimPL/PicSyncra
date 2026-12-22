from unittest.mock import patch

from picsyncra import web_data


def test_variants_keep_separate_ids_without_ean_and_never_query_remote():
    records = [{"PRODUCT_ID": str(i), "EAN": "BRAK-EAN", "NAZWA": "A", "TYP": "B",
                "MODEL": "C", "KOLOR1": f"kolor{i}"} for i in range(35)]
    records.append(dict(records[0], PRODUCT_ID="other", MODEL="D"))
    with patch.object(web_data, "prepare_excel_lists", return_value={web_data.ENTRY_RECORDS_KEY: records}), \
         patch.object(web_data, "find_product_photos", return_value=[]) as photos:
        variants = web_data.product_variants("A", "B", "C")
    assert len(variants) == 35
    assert {v["product_id"] for v in variants} == {str(i) for i in range(35)}
    assert variants[0]["photo_count"] == 0
    assert variants[0]["ftp"] is None and variants[0]["sql"] is None
    assert all(c.kwargs == {"include_ftp": False, "include_sql": False} for c in photos.call_args_list)


def test_open_variant_protects_unsaved_changes():
    import subprocess
    from pathlib import Path
    script = Path("picsyncra/web/static/variants.js").read_text("utf8")
    subprocess.run(["node", "-e", script + """
        const assert = require("node:assert/strict");
        let allow = false, opened = null, cleared = false;
        const window = {confirm: () => allow};
        function hasPendingUserChanges() { return true; }
        function resetCurrentDraft() { cleared = true; }
        function fillForm(entry) { opened = entry.product_id; }
        function closeModals() {}
        openVariant({product_id:"2"});
        assert.equal(opened, null);
        assert.equal(cleared, false);
        allow = true;
        openVariant({product_id:"2"});
        assert.equal(opened, "2");
        assert.equal(cleared, true);
        const state = {};
        rememberVariantSources({product_id:"2", ean:"1"}, "ftp", [{ftp:true}]);
        rememberVariantSources({product_id:"2", ean:"2"}, "sql", [{sql:true}]);
        assert.ok(!state.variantSources.get("2").ftp);
    """], check=True)


def test_verified_absence_and_failed_lookup_are_different():
    presence = {}
    with patch.object(web_data, "list_remote_files_for_ean", return_value={}), \
         patch.dict(web_data.config.CONFIG, {web_data.ft: True}):
        web_data.find_product_photos({"ean":"5901234567890"}, include_local=False,
                                     include_sql=False, source_presence=presence)
        assert presence == {"ftp": False}
        presence.clear()
        with patch.object(web_data, "list_remote_files_for_ean", side_effect=OSError):
            web_data.find_product_photos({"ean":"5901234567890"}, include_local=False,
                                         include_sql=False, source_presence=presence)
        assert presence == {}


def test_local_blank_ean_never_loads_another_products_photo(tmp_path):
    (tmp_path / "5901234567890_01.jpg").touch()
    (tmp_path / "BRAK-EAN_02.jpg").touch()
    with patch.object(web_data, "build_product_directory", return_value=str(tmp_path)), \
         patch.object(web_data, "_get_file_index", return_value=None), \
         patch.object(web_data, "list_remote_files_for_ean") as ftp:
        photos = web_data.find_product_photos({"product_id":"a", "ean":""})
        ftp.assert_not_called()
        assert [p["filename"] for p in photos] == ["BRAK-EAN_02.jpg"]
