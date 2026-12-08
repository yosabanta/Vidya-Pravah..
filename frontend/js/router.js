/* VidyaPravah — Frontend Routing & Query Utilities */
(function (global) {
  'use strict';

  function getParam(name) {
    const params = new URLSearchParams(window.location.search);
    return params.get(name);
  }

  function getBasePrefix() {
    const path = window.location.pathname.replace(/\\/g, '/');
    if (path.includes('/pages/')) {
      return '../../';
    }
    return './';
  }

  function resolvePath(relFromFrontendRoot) {
    return getBasePrefix() + relFromFrontendRoot.replace(/^\/+/, '');
  }

  function goTo(relFromFrontendRoot) {
    window.location.href = resolvePath(relFromFrontendRoot);
  }

  global.VP = global.VP || {};
  global.VP.router = {
    getParam,
    getBasePrefix,
    resolvePath,
    goTo
  };
})(window);
