/* VidyaPravah — Global Bootstrapper */
(function (global) {
  'use strict';

  function init(config) {
    if (config && config.shell) {
      return VP.nav.mountShell(config.shell);
    }
    return VP.auth.getCurrentUser();
  }

  global.VP = global.VP || {};
  global.VP.app = { init };
})(window);
