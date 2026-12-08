/* VidyaPravah — Module 5: Notices, External-URL Materials & Help-a-Friend Mock OTP (FastAPI Adapter) */
(function (global) {
  'use strict';

  function normalizeNotice(n) {
    if (!n) return null;
    return {
      ...n,
      subject: n.category,
      body: n.content,
      authorId: n.created_by,
      authorName: n.created_by_name,
      authorRole: n.created_by_role,
      createdAt: n.created_at
    };
  }

  function normalizeMaterial(m) {
    if (!m) return null;
    return {
      ...m,
      resourceType: m.resource_type,
      externalUrl: m.external_url,
      authorId: m.created_by,
      authorName: m.created_by_name,
      createdAt: m.created_at
    };
  }

  function normalizeHelp(h) {
    if (!h) return null;
    const statusMap = {
      'Pending OTP': 'PENDING_OTP',
      Verified: 'COMPLETED',
      Failed: 'FAILED',
      Expired: 'FAILED'
    };
    return {
      ...h,
      studentId: h.requester_id,
      studentName: h.requester_name,
      friendRoll: h.friend_identifier,
      friendName: h.friend_name,
      category: h.help_type,
      mockOtp: h.mock_otp_preview || null,
      status: statusMap[h.status] || h.status,
      createdAt: h.created_at
    };
  }

  const NOTICE_CATS = new Set(['Academic', 'Hostel', 'Placement', 'Events', 'Urgent']);
  const MATERIAL_TYPES = new Set(['PDF', 'Slides', 'Notes', 'Video', 'Link']);
  const HELP_TYPES = new Set(['Parcel', 'Gate Pass Assistance', 'Books', 'Medical', 'Other']);

  async function getNotices() {
    const rows = await VP.api.get('/notices/');
    return rows.map(normalizeNotice);
  }

  async function createNotice(authorUser, { title, subject, body, attachmentUrl, hostel, pinned }) {
    const cat = NOTICE_CATS.has(subject) ? subject : 'Academic';
    const contentText = attachmentUrl && String(attachmentUrl).trim()
      ? `${body.trim()}\n\nAttachment: ${String(attachmentUrl).trim()}`
      : body.trim();
    const doc = await VP.api.post('/notices/', {
      title: title.trim(),
      content: contentText,
      category: cat,
      target_roles: [],
      hostel: hostel || null,
      pinned: Boolean(pinned)
    });
    return normalizeNotice(doc);
  }

  async function deleteNotice(id) {
    await VP.api.del(`/notices/${encodeURIComponent(id)}`);
  }

  async function getMaterials() {
    const rows = await VP.api.get('/materials/');
    return rows.map(normalizeMaterial);
  }

  async function createMaterial(authorUser, { title, subject, resourceType, description, externalUrl, semester, department }) {
    let normalizedType = 'Link';
    if (MATERIAL_TYPES.has(resourceType)) normalizedType = resourceType;
    else if (String(resourceType || '').toLowerCase().includes('pdf')) normalizedType = 'PDF';
    else if (String(resourceType || '').toLowerCase().includes('video')) normalizedType = 'Video';
    else if (String(resourceType || '').toLowerCase().includes('slide')) normalizedType = 'Slides';
    else if (String(resourceType || '').toLowerCase().includes('note')) normalizedType = 'Notes';

    const doc = await VP.api.post('/materials/', {
      title: title.trim(),
      subject: subject.trim(),
      semester: semester || '1',
      department: department || authorUser?.department || 'General',
      description: (description || '').trim(),
      resource_type: normalizedType,
      external_url: externalUrl.trim()
    });
    return normalizeMaterial(doc);
  }

  async function deleteMaterial(id) {
    await VP.api.del(`/materials/${encodeURIComponent(id)}`);
  }

  async function getHelpRequests() {
    const rows = await VP.api.get('/help-a-friend/');
    return rows.map(normalizeHelp);
  }

  async function createHelpRequest(studentUser, { friendName, friendRoll, category, details }) {
    const helpType = HELP_TYPES.has(category) ? category : 'Other';
    const doc = await VP.api.post('/help-a-friend/', {
      friend_name: (friendName || friendRoll || 'Peer').trim(),
      friend_identifier: (friendRoll || '').trim().toUpperCase(),
      help_type: helpType,
      details: details.trim()
    });
    return normalizeHelp(doc);
  }

  async function verifyHelpOtp(id, enteredOtp) {
    try {
      const doc = await VP.api.post(`/help-a-friend/${encodeURIComponent(id)}/verify`, {
        otp: String(enteredOtp || '').trim()
      });
      return { ok: true, request: normalizeHelp(doc) };
    } catch (err) {
      return { ok: false, error: err.message || 'Incorrect mock OTP.' };
    }
  }

  global.VP = global.VP || {};
  global.VP.campus = {
    getNotices,
    createNotice,
    deleteNotice,
    getMaterials,
    createMaterial,
    deleteMaterial,
    getHelpRequests,
    createHelpRequest,
    verifyHelpOtp
  };
})(window);
