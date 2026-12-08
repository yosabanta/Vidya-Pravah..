/* VidyaPravah — Module 1: Complaint Management & SLA Tracking (FastAPI Adapter) */
(function (global) {
  'use strict';

  const CAT_TO_BACKEND = {
    'IT & Network': 'IT',
    'Hostel Maintenance': 'Maintenance',
    'Academic & Labs': 'Academic',
    'Dining & Mess': 'Food',
    'Campus Security': 'General',
    IT: 'IT',
    Maintenance: 'Maintenance',
    Cleanliness: 'Cleanliness',
    Academic: 'Academic',
    Food: 'Food',
    General: 'General'
  };

  const CAT_TO_FRONTEND = {
    IT: 'IT & Network',
    Maintenance: 'Hostel Maintenance',
    Academic: 'Academic & Labs',
    Food: 'Dining & Mess',
    General: 'Campus Security',
    Cleanliness: 'Cleanliness'
  };

  const STATUS_TO_FRONTEND = {
    Pending: 'SUBMITTED',
    Assigned: 'ASSIGNED',
    'In Progress': 'IN_PROGRESS',
    Resolved: 'RESOLVED',
    Closed: 'RESOLVED',
    Reopened: 'REOPENED',
    Overdue: 'OVERDUE'
  };

  const STATUS_TO_BACKEND = {
    SUBMITTED: 'Pending',
    ASSIGNED: 'Assigned',
    IN_PROGRESS: 'In Progress',
    RESOLVED: 'Resolved',
    CLOSED: 'Closed',
    REOPENED: 'Reopened',
    Pending: 'Pending',
    Assigned: 'Assigned',
    'In Progress': 'In Progress',
    Resolved: 'Resolved',
    Closed: 'Closed'
  };

  function normalizeComplaint(c) {
    if (!c) return null;
    const frontendStatus = STATUS_TO_FRONTEND[c.status] || c.status;
    const effStatus = STATUS_TO_FRONTEND[c.effective_status] || frontendStatus;
    const frontendCat = c.scope === 'Hostel' && c.category === 'Maintenance'
      ? 'Hostel Maintenance'
      : (CAT_TO_FRONTEND[c.category] || c.category);

    const timeline = Array.isArray(c.history)
      ? c.history.slice().reverse().map(h => ({
          status: STATUS_TO_FRONTEND[h.status] || h.status,
          note: h.note || h.action,
          at: h.timestamp,
          actor: h.actor_name || h.actor_role || ''
        }))
      : [];

    return {
      ...c,
      studentId: c.created_by,
      studentName: c.created_by_name,
      studentRoll: '',
      studentHostel: c.hostel || (c.scope === 'Hostel' ? 'H1' : 'Campus'),
      category: frontendCat,
      rawCategory: c.category,
      subject: c.title,
      department: c.scope === 'Hostel' ? 'Hostel Operations' : 'Campus Operations',
      assignedToId: c.assigned_to || '',
      assignedToName: c.assigned_to_name || '',
      assignedToRole: '',
      status: frontendStatus,
      effectiveBackendStatus: effStatus,
      resolutionNotes: c.resolution_notes || '',
      slaDeadline: c.sla_deadline,
      slaHours: c.sla_hours,
      isOverdue: Boolean(c.is_overdue),
      timeline,
      createdAt: c.created_at,
      updatedAt: c.updated_at
    };
  }

  async function getAll(filters = {}) {
    const params = new URLSearchParams();
    if (filters.status) params.set('status', STATUS_TO_BACKEND[filters.status] || filters.status);
    if (filters.category) params.set('category', CAT_TO_BACKEND[filters.category] || filters.category);
    if (filters.hostel) params.set('hostel', filters.hostel);
    const qs = params.toString() ? `?${params.toString()}` : '';
    const rows = await VP.api.get(`/complaints/${qs}`);
    return rows.map(normalizeComplaint);
  }

  async function getById(id) {
    try {
      const doc = await VP.api.get(`/complaints/${encodeURIComponent(id)}`);
      return normalizeComplaint(doc);
    } catch (e) {
      return null;
    }
  }

  async function getForRole() {
    // Backend already filters complaints strictly by caller's role, hostel, or assignment
    return getAll();
  }

  async function createComplaint(user, { category, subject, description, referenceUrl, priority, location }) {
    const backendCat = CAT_TO_BACKEND[category] || 'General';
    const isHostel = category === 'Hostel Maintenance' || (user && user.studentType === 'HOSTELER' && backendCat === 'Maintenance');
    const finalDesc = referenceUrl && String(referenceUrl).trim()
      ? `${description.trim()}\n\nReference: ${String(referenceUrl).trim()}`
      : description.trim();

    const doc = await VP.api.post('/complaints/', {
      title: subject.trim(),
      description: finalDesc,
      category: backendCat,
      priority: priority || 'Medium',
      scope: isHostel && user?.hostel ? 'Hostel' : 'Campus',
      hostel: isHostel ? (user?.hostel || 'H1') : null,
      location: location || null
    });
    return normalizeComplaint(doc);
  }

  async function assignComplaint(id, assigneeUser) {
    const doc = await VP.api.post(`/complaints/${encodeURIComponent(id)}/assign`, {
      assigned_to: assigneeUser.id || assigneeUser
    });
    return normalizeComplaint(doc);
  }

  async function updateStatus(id, newStatus, resolutionNotes) {
    const backendStatus = STATUS_TO_BACKEND[newStatus] || newStatus;
    const doc = await VP.api.patch(`/complaints/${encodeURIComponent(id)}/status`, {
      status: backendStatus,
      note: (resolutionNotes || '').trim() || null
    });
    return normalizeComplaint(doc);
  }

  async function reopenComplaint(id, reason) {
    const doc = await VP.api.post(`/complaints/${encodeURIComponent(id)}/reopen`, {
      reason: (reason || 'Reopened by student').trim()
    });
    return normalizeComplaint(doc);
  }

  async function getSlaPolicies() {
    const rawMap = await VP.api.get('/complaints/sla-policies');
    return Object.entries(rawMap).map(([category, hours]) => ({
      category,
      resolutionHours: Number(hours)
    }));
  }

  async function saveSlaPolicies(policiesInput) {
    const payloadMap = {};
    if (Array.isArray(policiesInput)) {
      policiesInput.forEach(p => {
        const cat = CAT_TO_BACKEND[p.category] || p.category;
        payloadMap[cat] = Number(p.resolutionHours) || 24;
      });
    } else if (policiesInput && typeof policiesInput === 'object') {
      Object.entries(policiesInput).forEach(([k, v]) => {
        payloadMap[CAT_TO_BACKEND[k] || k] = Number(v) || 24;
      });
    }
    const updated = await VP.api.put('/complaints/sla-policies', { policies: payloadMap });
    return Object.entries(updated).map(([category, hours]) => ({
      category,
      resolutionHours: Number(hours)
    }));
  }

  function effectiveStatus(c) {
    if (!c) return 'SUBMITTED';
    if (c.isOverdue || VP.ui.isComplaintOverdue(c)) return 'OVERDUE';
    return c.status;
  }

  global.VP = global.VP || {};
  global.VP.complaints = {
    normalizeComplaint,
    getAll,
    getById,
    getForRole,
    createComplaint,
    assignComplaint,
    updateStatus,
    reopenComplaint,
    getSlaPolicies,
    saveSlaPolicies,
    effectiveStatus
  };
})(window);
