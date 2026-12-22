(function registerProcessJobs(global) {
  "use strict";

  global.PicSyncra = global.PicSyncra || {};

  function activeJobFrom(payload) {
    if (payload?.current && typeof payload.current === "object") {
      return payload.current;
    }
    return (payload?.jobs || []).find((job) =>
      ["queued", "running"].includes(job?.status)
    ) || null;
  }

  class ProcessJobsController {
    constructor(options = {}) {
      this.fetchJobs = options.fetchJobs || (() => Promise.resolve({ jobs: [] }));
      this.render = options.render || (() => {});
      this.timerApi = options.timerApi || global;
      this.inFlight = null;
      this.runtimeVersion = null;
      this.activeJob = null;
    }

    refresh(runtimeVersion) {
      if (runtimeVersion !== undefined) this.runtimeVersion = runtimeVersion;
      if (this.inFlight) return this.inFlight;

      const requestState = {
        runtimeVersion: this.runtimeVersion,
        activeJob: this.activeJob,
      };
      let request;
      try {
        request = Promise.resolve(this.fetchJobs(requestState));
      } catch (error) {
        request = Promise.reject(error);
      }
      this.inFlight = request
        .then((payload) => {
          const previousActiveJob = this.activeJob;
          this.activeJob = activeJobFrom(payload);
          this.render(payload, {
            runtimeVersion: this.runtimeVersion,
            activeJob: this.activeJob,
            previousActiveJob,
          });
          return payload;
        })
        .finally(() => {
          this.inFlight = null;
        });
      return this.inFlight;
    }
  }

  global.PicSyncra.retryActions = function (row, item, action, request, refresh) {
    for (const stage of item.stages || []) {
      const url = "/api/process-jobs/" + encodeURIComponent(item.job_id) + "/retry/" + stage;
      const label = stage.toUpperCase();
      action(row, "Sprawdź " + label, async (button) => {
        let result;
        try {
          result = await request(url + "?check=true", {method: "POST"});
        } catch (error) {
          button.textContent = error.message || "Nie można potwierdzić stanu";
          return;
        }
        button.remove();
        if (!result.count) return refresh();
        action(row, "Ponów " + label + " (" + result.count + ")", async () => {
          await request(url, {method: "POST"});
          await refresh();
        });
      });
    }
  };

  global.PicSyncra.ProcessJobsController = ProcessJobsController;
})(window);
