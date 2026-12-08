/* VidyaPravah — Module 2: Hostel Gate Pass Management, Segno QR & Atomic Verification */
(function (global) {
  'use strict';

  function normalizePass(p) {
    if (!p) return null;
    const statusUpper = String(p.status || 'Pending').toUpperCase();
    const tokenObj = p.qr_token || null;
    return {
      ...p,
      studentId: p.student_id,
      studentName: p.student_name,
      studentRoll: p.roll_number || '',
      departureAt: p.departure_time,
      expectedReturnAt: p.expected_return_time,
      status: statusUpper,
      wardenRemarks: p.decision_note || '',
      reviewedBy: p.decided_by_name || '',
      reviewedAt: p.decided_at || null,
      qrToken: tokenObj ? (tokenObj.token || tokenObj.token_preview || '') : '',
      qrTokenMeta: tokenObj,
      qrUsed: tokenObj ? tokenObj.status === 'Used' : statusUpper === 'USED',
      qrUsedAt: tokenObj ? tokenObj.used_at : null,
      createdAt: p.created_at
    };
  }

  function normalizeLog(l) {
    if (!l) return null;
    return {
      ...l,
      token: l.token_preview,
      passId: l.gate_pass_id,
      studentName: l.student_name || '-',
      guardName: l.guard_name,
      reason: l.message,
      result: l.result === 'USED' ? 'ALREADY_USED' : l.result,
      scannedAt: l.timestamp
    };
  }

  async function getAllPasses() {
    const rows = await VP.api.get('/gatepasses/');
    return rows.map(normalizePass);
  }

  async function getPassById(id) {
    try {
      const doc = await VP.api.get(`/gatepasses/${encodeURIComponent(id)}`);
      return normalizePass(doc);
    } catch (e) {
      return null;
    }
  }

  async function getPassQr(passId) {
    return VP.api.get(`/gatepasses/${encodeURIComponent(passId)}/qr`);
  }

  async function getGuardLogs() {
    const rows = await VP.api.get('/gatepasses/logs');
    return rows.map(normalizeLog);
  }

  async function requestPass(studentUser, { reason, departureAt, expectedReturnAt, destination, passType }) {
    if (studentUser && (studentUser.role !== 'STUDENT' || !studentUser.hostel)) {
      return { ok: false, error: 'Only registered Hostelers (H1/H2) can request hostel gate passes.' };
    }
    if (!reason || !departureAt || !expectedReturnAt || !destination.trim()) {
      return { ok: false, error: 'Please complete all gate pass fields.' };
    }
    if (new Date(expectedReturnAt) <= new Date(departureAt)) {
      return { ok: false, error: 'Expected return date/time must be after departure date/time.' };
    }
    try {
      const doc = await VP.api.post('/gatepasses/', {
        reason: reason.trim(),
        destination: destination.trim(),
        pass_type: passType || 'Day Out',
        hostel: studentUser?.hostel || null,
        departure_time: departureAt,
        expected_return_time: expectedReturnAt
      });
      return { ok: true, pass: normalizePass(doc) };
    } catch (err) {
      return { ok: false, error: err.message || 'Could not submit gate pass.' };
    }
  }

  async function decidePass(passId, decision, remarks) {
    try {
      const backendDecision = String(decision).toUpperCase() === 'APPROVED' ? 'Approved' : 'Rejected';
      const doc = await VP.api.post(`/gatepasses/${encodeURIComponent(passId)}/decide`, {
        decision: backendDecision,
        note: (remarks || '').trim() || null
      });
      return { ok: true, pass: normalizePass(doc) };
    } catch (err) {
      return { ok: false, error: err.message || 'Decision failed.' };
    }
  }

  async function revokePass(passId, reason) {
    try {
      const doc = await VP.api.post(`/gatepasses/${encodeURIComponent(passId)}/revoke`, {
        reason: (reason || 'Revoked by hostel authority').trim()
      });
      return { ok: true, pass: normalizePass(doc) };
    } catch (err) {
      return { ok: false, error: err.message || 'Revocation failed.' };
    }
  }

  async function verifyQrToken(rawToken) {
    const tokenStr = (rawToken || '').trim();
    if (!tokenStr) {
      return { state: 'INVALID', reason: 'Empty or unreadable QR token.' };
    }
    try {
      const res = await VP.api.post('/gatepasses/verify', { token: tokenStr });
      const gp = res.gate_pass ? normalizePass(res.gate_pass) : null;
      const state = res.result === 'USED' ? 'ALREADY_USED' : res.result;
      const record = gp ? {
        token: gp.qrToken || tokenStr,
        passId: gp.id,
        studentName: gp.studentName,
        studentRoll: gp.studentRoll,
        hostel: gp.hostel,
        destination: gp.destination,
        usedAt: gp.qrUsedAt || res.timestamp,
        expiresAt: gp.qrTokenMeta ? gp.qrTokenMeta.expires_at : gp.expectedReturnAt
      } : { token: tokenStr };
      return {
        state,
        valid: res.valid,
        reason: res.message,
        record
      };
    } catch (err) {
      return { state: 'INVALID', token: tokenStr, reason: err.message || 'Verification failed.' };
    }
  }

  global.VP = global.VP || {};
  global.VP.gatePasses = {
    getAllPasses,
    getPassById,
    getPassQr,
    getGuardLogs,
    requestPass,
    decidePass,
    revokePass,
    verifyQrToken
  };
})(window);
