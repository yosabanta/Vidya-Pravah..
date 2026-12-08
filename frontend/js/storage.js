/* VidyaPravah — Minimal UI & Transient Flow State Storage
 * Primary institutional data lives in the FastAPI backend.
 * LocalStorage stores ONLY non-sensitive UI state and cached session metadata (never passwords or biometric vectors).
 */
(function (global) {
  'use strict';

  const PREFIX = 'vp_proto_';

  const COLLECTIONS = {
    sla_policies: 'sla_policies'
  };

  function key(name) {
    return PREFIX + name;
  }

  function readObj(name, fallback) {
    try {
      const raw = sessionStorage.getItem(key(name)) || localStorage.getItem(key(name));
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === 'object' ? parsed : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function writeObj(name, obj) {
    try {
      if (obj === null || obj === undefined) {
        sessionStorage.removeItem(key(name));
        localStorage.removeItem(key(name));
      } else {
        sessionStorage.setItem(key(name), JSON.stringify(obj));
      }
    } catch (e) { /* ignore */ }
    return obj;
  }

  function readList(name) {
    try {
      const raw = localStorage.getItem(key(name));
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) {
      return [];
    }
  }

  function writeList(name, list) {
    try {
      localStorage.setItem(key(name), JSON.stringify(list));
    } catch (e) { /* ignore */ }
    return list;
  }

  function getSession() {
    try {
      const raw = localStorage.getItem(key('session'));
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function setSession(sessionObj) {
    try {
      if (!sessionObj) {
        localStorage.removeItem(key('session'));
        return null;
      }
      // Never persist sensitive fields like password or faceDescriptor
      const safe = {
        userId: sessionObj.userId || sessionObj.id || '',
        role: sessionObj.role || '',
        fullName: sessionObj.fullName || sessionObj.name || '',
        email: sessionObj.email || '',
        hostel: sessionObj.hostel || null,
        rollNumber: sessionObj.rollNumber || sessionObj.roll_number || null,
        employeeId: sessionObj.employeeId || sessionObj.employee_id || null,
        department: sessionObj.department || null,
        studentType: sessionObj.studentType || (sessionObj.hostel ? 'HOSTELER' : 'DAY_SCHOLAR'),
        loggedInAt: sessionObj.loggedInAt || new Date().toISOString()
      };
      localStorage.setItem(key('session'), JSON.stringify(safe));
      return safe;
    } catch (e) {
      return null;
    }
  }

  // Purge legacy insecure localStorage prototype collections if present
  (function cleanupLegacyKeys() {
    try {
      [
        'vp_proto_users',
        'vp_proto_complaints',
        'vp_proto_gate_passes',
        'vp_proto_qr_approvals',
        'vp_proto_guard_logs',
        'vp_proto_roles',
        'vp_proto_skills',
        'vp_proto_courses',
        'vp_proto_attendance_sessions',
        'vp_proto_attendance_tokens',
        'vp_proto_attendance_records',
        'vp_proto_notices',
        'vp_proto_materials',
        'vp_proto_help_requests',
        'vp_proto_notifications',
        'vp_proto_activity'
      ].forEach(k => localStorage.removeItem(k));
    } catch (e) { /* ignore */ }
  })();

  global.VP = global.VP || {};
  global.VP.storage = {
    COLLECTIONS,
    readList,
    writeList,
    readObj,
    writeObj,
    getSession,
    setSession
  };
})(window);
