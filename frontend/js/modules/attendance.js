/* VidyaPravah — Module 4: Segno Attendance QR, AES-256-GCM Biometrics & Blink Liveness */
(function (global) {
  'use strict';

  function normalizeSession(s) {
    if (!s) return null;
    return {
      ...s,
      teacherId: s.created_by,
      teacherName: s.created_by_name,
      assignedToId: s.assigned_to || null,
      assignedToName: s.assigned_to_name || null,
      attendanceMode: s.attendance_mode || 'BIOMETRIC_AND_QR',
      allowQrFallback: Boolean(s.allow_qr_fallback ?? true),
      className: s.course_code || s.department,
      status: String(s.status || 'Active').toUpperCase(),
      presenceMode: 'MODE_B_QR',
      tokenObj: s.active_token ? {
        ...s.active_token,
        sessionId: s.id,
        expired: !s.active_token.active,
        issuedAt: s.active_token.issued_at,
        expiresAt: s.active_token.expires_at
      } : null,
      presentCount: s.present_count ?? 0,
      createdAt: s.created_at,
      closedAt: s.closed_at
    };
  }

  function normalizeRecord(r, sessMap = {}) {
    if (!r) return null;
    const sess = sessMap[r.session_id] || null;
    return {
      ...r,
      sessionId: r.session_id,
      subject: sess ? sess.subject : (r.subject || r.session_id),
      className: sess ? sess.className : '',
      studentId: r.student_id,
      studentName: r.student_name,
      studentRoll: r.roll_number || '',
      livenessPassed: Boolean(r.liveness_passed),
      verificationMethod: r.verification_method || 'BIOMETRIC_LIVENESS_QR',
      distance: r.distance !== null && r.distance !== undefined
        ? Number(r.distance).toFixed(3)
        : (r.confidence_score !== null && r.confidence_score !== undefined ? Number(r.confidence_score).toFixed(3) : '—'),
      status: String(r.status || 'Present').toUpperCase(),
      checkedInAt: r.marked_at
    };
  }

  async function getSessions() {
    const rows = await VP.api.get('/attendance/sessions');
    return rows.map(normalizeSession);
  }

  async function getTokens() {
    const sessions = await getSessions();
    return sessions.filter(s => s.tokenObj).map(s => s.tokenObj);
  }

  async function getSessionQr(sessionId) {
    return VP.api.get(`/attendance/sessions/${encodeURIComponent(sessionId)}/qr`);
  }

  async function getRecords(sessionId) {
    if (sessionId) {
      const [rows, sessions] = await Promise.all([
        VP.api.get(`/attendance/sessions/${encodeURIComponent(sessionId)}/records`),
        getSessions()
      ]);
      const sessMap = Object.fromEntries(sessions.map(s => [s.id, s]));
      return rows.map(r => normalizeRecord(r, sessMap));
    }
    const user = VP.auth.getCurrentUser();
    if (user && user.role === 'STUDENT') {
      const [rows, sessions] = await Promise.all([
        VP.api.get('/attendance/my-records'),
        getSessions()
      ]);
      const sessMap = Object.fromEntries(sessions.map(s => [s.id, s]));
      return rows.map(r => normalizeRecord(r, sessMap));
    }
    const sessions = await getSessions();
    const sessMap = Object.fromEntries(sessions.map(s => [s.id, s]));
    const all = await Promise.all(
      sessions.map(s => VP.api.get(`/attendance/sessions/${encodeURIComponent(s.id)}/records`).catch(() => []))
    );
    return all.flat().map(r => normalizeRecord(r, sessMap));
  }

  async function createSession(teacherUser, { className, subject, assignedTo, attendanceMode, allowQrFallback }) {
    const doc = await VP.api.post('/attendance/sessions', {
      subject: (subject || '').trim(),
      course_code: (className || 'COURSE').trim(),
      department: teacherUser?.department || 'General',
      semester: '1',
      room: (className || '').trim(),
      token_ttl_seconds: 30,
      assigned_to: assignedTo || null,
      attendance_mode: attendanceMode || 'BIOMETRIC_AND_QR',
      allow_qr_fallback: allowQrFallback !== undefined ? Boolean(allowQrFallback) : true
    });
    const session = normalizeSession(doc);
    return { session, tokenObj: session.tokenObj };
  }

  async function rotateToken(sessionId) {
    const doc = await VP.api.post(`/attendance/sessions/${encodeURIComponent(sessionId)}/rotate-token`, {});
    const session = normalizeSession(doc);
    return session.tokenObj;
  }

  async function closeSession(sessionId) {
    const doc = await VP.api.post(`/attendance/sessions/${encodeURIComponent(sessionId)}/close`, {});
    return normalizeSession(doc);
  }

  async function validateSessionToken(rawCode) {
    const code = (rawCode || '').trim();
    if (!code) return { ok: false, error: 'Please enter or scan a session token.' };
    try {
      const res = await VP.api.post('/attendance/validate-token', { token: code });
      if (!res.ok) return { ok: false, error: res.error || 'Invalid token.' };
      return {
        ok: true,
        session: normalizeSession(res.session),
        biometricEnrolled: Boolean(res.biometric_enrolled),
        requiresBiometric: Boolean(res.requires_biometric)
      };
    } catch (err) {
      return { ok: false, error: err.message || 'Unable to validate attendance token.' };
    }
  }

  async function submitCheckIn(studentUser, { sessionId, token, verificationReceiptId }) {
    try {
      const record = await VP.api.post('/attendance/check-in', {
        token,
        verification_receipt_id: verificationReceiptId || null
      });
      return {
        ok: true,
        record: normalizeRecord(record),
        session: { id: sessionId }
      };
    } catch (err) {
      const status =
        err.code === 'DUPLICATE_ATTENDANCE' ? 'DUPLICATE' :
        err.code === 'EXPIRED_ATTENDANCE_TOKEN' ? 'EXPIRED' : 'FAILED';
      return {
        ok: false,
        status,
        reason: err.message || 'Check-in failed.'
      };
    }
  }

  async function manualMarkStudent(sessionId, studentId, note) {
    const rec = await VP.api.post(`/attendance/sessions/${encodeURIComponent(sessionId)}/manual-mark`, {
      student_id: studentId,
      note: note || 'Manual classroom verification'
    });
    return normalizeRecord(rec);
  }

  async function buildCsv(sessionId) {
    return VP.api.downloadText(`/attendance/sessions/${encodeURIComponent(sessionId)}/export.csv`);
  }

  async function getBiometricStatus() {
    return VP.api.get('/attendance/biometric/status');
  }

  async function getAdminBiometricOverview() {
    return VP.api.get('/attendance/biometric/admin-overview');
  }

  async function setBiometricConsent(consentGiven) {
    return VP.api.post('/attendance/biometric/consent', {
      consent_given: Boolean(consentGiven),
      consent_version: 'v1.0',
      descriptor_version: 'face-api-v1',
      model_name: 'face_recognition_model'
    });
  }

  async function enrollBiometric(samples, isReenroll = false) {
    const endpoint = isReenroll ? '/attendance/biometric/re-enroll' : '/attendance/biometric/enroll';
    return VP.api.post(endpoint, {
      samples,
      descriptor_version: 'face-api-v1',
      model_name: 'face_recognition_model'
    });
  }

  async function revokeBiometricData() {
    return VP.api.del('/attendance/biometric');
  }

  async function createLivenessChallenge() {
    return VP.api.post('/attendance/liveness/challenge', {});
  }

  async function verifyLiveness(challengeId, earSamples) {
    return VP.api.post('/attendance/liveness/verify', {
      challenge_id: challengeId,
      ear_samples: earSamples
    });
  }

  async function verifyBiometricFace(challengeId, descriptor) {
    return VP.api.post('/attendance/biometric/verify', {
      challenge_id: challengeId,
      descriptor
    });
  }

  global.VP = global.VP || {};
  global.VP.attendance = {
    getSessions,
    getTokens,
    getSessionQr,
    getRecords,
    createSession,
    rotateToken,
    closeSession,
    validateSessionToken,
    submitCheckIn,
    manualMarkStudent,
    buildCsv,
    getBiometricStatus,
    getAdminBiometricOverview,
    setBiometricConsent,
    enrollBiometric,
    revokeBiometricData,
    createLivenessChallenge,
    verifyLiveness,
    verifyBiometricFace
  };
})(window);
