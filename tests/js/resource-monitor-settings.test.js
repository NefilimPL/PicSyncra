const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(
  path.join(__dirname, '../../picsyncra/web/static/settings-ui.js'), 'utf8'
);

function renderMonitorSettings(monitor) {
  const fields = new Map();
  let serialize;
  const context = vm.createContext({
    state: { settings: { resource_monitor: monitor } },
    document: {
      createElement: () => ({ dataset: {}, addEventListener() {}, setAttribute() {}, append() {} }),
    },
    settingsOutput: { appendChild() {} },
    settingsFieldGroup() {},
    actionRow() {},
    inputField() {},
    checkField(name, _label, checked) { fields.set(name, checked); },
    settingsSaveButton(_form, buildPayload) { serialize = buildPayload; },
    updateResourceMonitorTestUi() {},
  });
  vm.runInContext(source + '\nrenderSettingsResourceMonitor();', context);
  return { fields, serialize };
}

test('monitor alert toggle defaults on and restores saved off state', () => {
  assert.equal(renderMonitorSettings({}).fields.get('alerts_enabled'), true);
  assert.equal(renderMonitorSettings({ alerts_enabled: false }).fields.get('alerts_enabled'), false);
});

test('saving the monitor form sends false for an unchecked alert toggle', () => {
  const { serialize } = renderMonitorSettings({});
  const values = new Map([['show_status', 'on'], ['cpu_percent_threshold', '35']]);
  let result = serialize(values).resource_monitor;
  assert.equal(result.alerts_enabled, false);
  assert.equal(result.show_status, true);
  assert.equal(result.cpu_percent_threshold, '35');
  values.set('alerts_enabled', 'on');
  result = serialize(values).resource_monitor;
  assert.equal(result.alerts_enabled, true);
});
