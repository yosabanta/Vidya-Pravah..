/* VidyaPravah — FastAPI JWT Authentication & 8-Role Access Control Adapter */
(function (global) {
  'use strict';

  const ROLES = [
    'STUDENT',
    'ADMIN',
    'WARDEN',
    'HOSTEL_FACULTY',
    'TEACHER',
    'LAB_ASSISTANT',
    'STAFF',
    'GUARD'
  ];

  const ROLE_LABELS = {
    STUDENT: 'Student Portal',
    ADMIN: 'Admin Control Tower',
    WARDEN: 'Warden Portal',
    HOSTEL_FACULTY: 'Hostel Faculty',
    TEACHER: 'Teacher Portal',
    LAB_ASSISTANT: 'Lab Assistant',
    STAFF: 'Staff Portal',
    GUARD: 'Security Guard'
  };

  const ROLE_DASHBOARDS = {
    STUDENT: 'pages/student/dashboard.html',
    ADMIN: 'pages/admin/dashboard.html',
    WARDEN: 'pages/warden/dashboard.html',
    HOSTEL_FACULTY: 'pages/hostel-faculty/dashboard.html',
    TEACHER: 'pages/teacher/dashboard.html',
    LAB_ASSISTANT: 'pages/lab-assistant/dashboard.html',
    STAFF: 'pages/staff/dashboard.html',
    GUARD: 'pages/guard/dashboard.html'
  };

  let cachedCurrentUser = null;

  function normalizeUser(u) {
    if (!u) return null;
    const isHosteler = Boolean(u.hostel);
    return {
      ...u,
      fullName: u.name || u.fullName || '',
      rollNumber: u.roll_number ?? u.rollNumber ?? null,
      registrationNumber: u.registration_number ?? u.registrationNumber ?? null,
      employeeId: u.employee_id ?? u.employeeId ?? null,
      studentType: u.role === 'STUDENT' ? (isHosteler ? 'HOSTELER' : 'DAY_SCHOLAR') : null,
      biometricConsent: Boolean(u.biometric_consent ?? u.biometricConsent),
      biometricEnrolled: Boolean(u.biometric_enrolled ?? u.biometricEnrolled),
      completedCourseIds: u.completed_courses ?? u.completedCourseIds ?? [],
      status: String(u.status || 'active').toUpperCase(),
      createdAt: u.created_at ?? u.createdAt,
      updatedAt: u.updated_at ?? u.updatedAt
    };
  }

  function getCurrentUser() {
    if (cachedCurrentUser) return cachedCurrentUser;
    const token = VP.api.getToken();
    if (!token) return null;
    const sess = VP.storage.getSession();
    return sess ? normalizeUser({
      id: sess.userId,
      name: sess.fullName,
      email: sess.email,
      role: sess.role,
      hostel: sess.hostel,
      roll_number: sess.rollNumber,
      employee_id: sess.employeeId,
      department: sess.department,
      status: 'active'
    }) : null;
  }

  async function fetchCurrentUser() {
    const token = VP.api.getToken();
    if (!token) {
      cachedCurrentUser = null;
      return null;
    }
    try {
      const apiUser = await VP.api.get('/auth/me');
      cachedCurrentUser = normalizeUser(apiUser);
      VP.storage.setSession({
        userId: cachedCurrentUser.id,
        role: cachedCurrentUser.role,
        fullName: cachedCurrentUser.fullName,
        email: cachedCurrentUser.email,
        hostel: cachedCurrentUser.hostel,
        rollNumber: cachedCurrentUser.rollNumber,
        employeeId: cachedCurrentUser.employeeId,
        department: cachedCurrentUser.department
      });
      return cachedCurrentUser;
    } catch (err) {
      cachedCurrentUser = null;
      return null;
    }
  }

  async function updateCurrentUser(patch) {
    const body = {};
    if (patch.fullName !== undefined || patch.name !== undefined) body.name = patch.fullName ?? patch.name;
    if (patch.phone !== undefined) body.phone = patch.phone;
    if (patch.department !== undefined) body.department = patch.department;
    if (patch.semester !== undefined) body.semester = patch.semester;
    if (patch.roomNumber !== undefined || patch.room_number !== undefined) body.room_number = patch.roomNumber ?? patch.room_number;
    if (patch.cgpa !== undefined) body.cgpa = patch.cgpa !== null && patch.cgpa !== '' ? Number(patch.cgpa) : null;
    if (patch.skills !== undefined) body.skills = patch.skills;
    if (patch.completedCourseIds !== undefined || patch.completed_courses !== undefined) {
      body.completed_courses = patch.completedCourseIds ?? patch.completed_courses;
    }

    let updated = cachedCurrentUser;
    if (Object.keys(body).length > 0) {
      const res = await VP.api.patch('/users/me', body);
      updated = normalizeUser(res);
    }

    if (patch.biometricConsent !== undefined) {
      if (patch.biometricConsent) {
        await VP.api.post('/attendance/biometric/consent', {
          consent_given: true,
          descriptor_version: 'browser-v1',
          model_name: 'face-api.js-metadata-only'
        });
      } else {
        await VP.api.del('/attendance/biometric');
      }
      updated = await fetchCurrentUser();
    }

    cachedCurrentUser = updated;
    return updated;
  }

  async function getUsers(filters = {}) {
    const params = new URLSearchParams();
    if (filters.role) params.set('role', filters.role);
    if (filters.hostel) params.set('hostel', filters.hostel);
    const qs = params.toString() ? `?${params.toString()}` : '';
    const rows = await VP.api.get(`/users/${qs}`);
    return rows.map(normalizeUser);
  }

  async function getHandlers() {
    const rows = await VP.api.get('/users/handlers');
    return rows.map(u => ({
      ...u,
      fullName: u.name
    }));
  }

  async function checkAuthStatus() {
    return VP.api.get('/auth/status', { auth: false });
  }

  async function registerStudent(data) {
    try {
      const isHosteler = data.studentType === 'HOSTELER';
      const payload = {
        name: (data.fullName || data.name || '').trim(),
        email: (data.email || '').trim().toLowerCase(),
        password: data.password,
        roll_number: data.rollNumber ? data.rollNumber.trim().toUpperCase() : null,
        registration_number: data.registrationNumber ? data.registrationNumber.trim().toUpperCase() : null,
        department: (data.department || 'General').trim(),
        semester: data.semester ? String(data.semester) : null,
        hostel: isHosteler ? (data.hostel === 'H2' ? 'H2' : 'H1') : null,
        cgpa: data.cgpa ? Number(data.cgpa) : null
      };
      const res = await VP.api.post('/auth/register', payload, { auth: false });
      VP.api.setToken(res.access_token);
      let user = normalizeUser(res.user);
      cachedCurrentUser = user;
      VP.storage.setSession({
        userId: user.id,
        role: user.role,
        fullName: user.fullName,
        email: user.email,
        hostel: user.hostel,
        rollNumber: user.rollNumber,
        department: user.department
      });
      if (data.biometricConsent) {
        await VP.api.post('/attendance/biometric/consent', {
          consent_given: true,
          descriptor_version: 'browser-v1',
          model_name: 'face-api.js-metadata-only'
        });
        user = await fetchCurrentUser();
      }
      VP.storage.writeObj('last_registration', { userId: user.id, email: user.email, role: user.role });
      return { ok: true, user };
    } catch (err) {
      return { ok: false, error: err.message || 'Registration failed.' };
    }
  }

  async function bootstrapAdmin(data) {
    try {
      const payload = {
        name: (data.fullName || data.name || '').trim(),
        email: (data.email || '').trim().toLowerCase(),
        password: data.password,
        employee_id: data.employeeId ? data.employeeId.trim().toUpperCase() : null,
        department: (data.department || 'Administration').trim()
      };
      const res = await VP.api.post('/auth/bootstrap-admin', payload, { auth: false });
      VP.api.setToken(res.access_token);
      const user = normalizeUser(res.user);
      cachedCurrentUser = user;
      VP.storage.setSession({
        userId: user.id,
        role: user.role,
        fullName: user.fullName,
        email: user.email,
        employeeId: user.employeeId,
        department: user.department
      });
      return { ok: true, user };
    } catch (err) {
      return { ok: false, error: err.message || 'Admin bootstrap failed.' };
    }
  }

  async function createPrototypeRoleUser(data) {
    try {
      const role = ROLES.includes(data.role) ? data.role : 'STUDENT';
      const payload = {
        name: (data.fullName || data.name || '').trim(),
        email: (data.email || '').trim().toLowerCase(),
        password: data.password,
        role,
        hostel: data.hostel || (role === 'WARDEN' || role === 'HOSTEL_FACULTY' ? 'H1' : null),
        roll_number: role === 'STUDENT' && data.rollNumber ? data.rollNumber.trim().toUpperCase() : null,
        registration_number: role === 'STUDENT' && data.registrationNumber ? data.registrationNumber.trim().toUpperCase() : null,
        employee_id: role !== 'STUDENT' && data.employeeId ? data.employeeId.trim().toUpperCase() : null,
        department: (data.department || 'Campus Operations').trim()
      };
      const user = await VP.api.post('/users/', payload);
      return { ok: true, user: normalizeUser(user) };
    } catch (err) {
      return { ok: false, error: err.message || 'Account creation failed.' };
    }
  }

  async function updateUserByAdmin(userId, patch) {
    const body = {};
    if (patch.role !== undefined) body.role = patch.role;
    if (patch.status !== undefined) body.status = String(patch.status).toLowerCase();
    if (patch.hostel !== undefined) body.hostel = patch.hostel;
    if (patch.department !== undefined) body.department = patch.department;
    const res = await VP.api.patch(`/users/${encodeURIComponent(userId)}`, body);
    return normalizeUser(res);
  }

  async function login(identifier, password, mode) {
    try {
      const res = await VP.api.post(
        '/auth/login',
        { email: (identifier || '').trim(), password },
        { auth: false }
      );
      const user = normalizeUser(res.user);
      if (mode === 'student' && user.role !== 'STUDENT') {
        return {
          ok: false,
          error: 'Please switch to the Staff & Faculty tab to sign in with role ' + user.role + '.'
        };
      }
      if (mode === 'staff' && user.role === 'STUDENT') {
        return { ok: false, error: 'Please switch to the Student tab to sign in as a student.' };
      }
      VP.api.setToken(res.access_token);
      cachedCurrentUser = user;
      VP.storage.setSession({
        userId: user.id,
        role: user.role,
        fullName: user.fullName,
        email: user.email,
        hostel: user.hostel,
        rollNumber: user.rollNumber,
        employeeId: user.employeeId,
        department: user.department
      });
      return { ok: true, user };
    } catch (err) {
      return { ok: false, error: err.message || 'Sign in failed.' };
    }
  }

  async function logout() {
    try {
      if (VP.api.getToken()) {
        await VP.api.post('/auth/logout', {});
      }
    } catch (e) { /* ignore revocation errors during logout */ }
    cachedCurrentUser = null;
    VP.api.clearSessionToken();
    VP.router.goTo('pages/auth/login.html');
  }

  async function requireRole(allowedRoles) {
    const user = await fetchCurrentUser();
    if (!user) {
      VP.api.clearSessionToken();
      VP.router.goTo('pages/auth/login.html');
      return null;
    }
    if (Array.isArray(allowedRoles) && allowedRoles.length && !allowedRoles.includes(user.role)) {
      VP.router.goTo(ROLE_DASHBOARDS[user.role] || 'pages/auth/login.html');
      return null;
    }
    return user;
  }

  function getDashboardUrl(role) {
    return VP.router.resolvePath(ROLE_DASHBOARDS[role] || 'pages/auth/login.html');
  }

  function getInitials(name) {
    if (!name) return 'VP';
    const parts = String(name).trim().split(/\s+/);
    return ((parts[0]?.[0] || '') + (parts[1]?.[0] || '')).toUpperCase() || 'VP';
  }

  global.VP = global.VP || {};
  global.VP.auth = {
    ROLES,
    ROLE_LABELS,
    ROLE_DASHBOARDS,
    normalizeUser,
    getUsers,
    getHandlers,
    getCurrentUser,
    fetchCurrentUser,
    updateCurrentUser,
    updateUserByAdmin,
    checkAuthStatus,
    registerStudent,
    bootstrapAdmin,
    createPrototypeRoleUser,
    login,
    logout,
    requireRole,
    getDashboardUrl,
    getInitials
  };
})(window);
