/* VidyaPravah — Module 3: Placement Readiness, Roles, Skills & Course Catalog (FastAPI Adapter) */
(function (global) {
  'use strict';

  function normalizeRole(r) {
    if (!r) return null;
    const reqs = Array.isArray(r.required_skills)
      ? r.required_skills.map(s => ({
          id: s.skill_id,
          skill_id: s.skill_id,
          name: s.skill_name || s.skill_id,
          weight: Number(s.weight) || 10,
          why: ''
        }))
      : (r.requiredSkills || []);
    return {
      ...r,
      name: r.title || r.name || '',
      cutoff: r.cutoff ?? 75,
      requiredSkills: reqs,
      createdAt: r.created_at ?? r.createdAt,
      updatedAt: r.updated_at ?? r.updatedAt
    };
  }

  function normalizeSkill(s) {
    if (!s) return null;
    return {
      ...s,
      domain: s.category || s.domain || 'Core',
      benchmarkLevel: s.benchmarkLevel ?? 3,
      whyItMatters: s.description || s.whyItMatters || ''
    };
  }

  function normalizeCourse(c) {
    if (!c) return null;
    return {
      ...c,
      associatedSkills: c.skill_ids || c.associatedSkills || [],
      pricingType: 'FREE',
      isPartner: false,
      hours: c.duration_hours ?? c.hours ?? 10
    };
  }

  async function getRoles() {
    const rows = await VP.api.get('/placement/roles');
    return rows.map(normalizeRole);
  }

  async function getSkills() {
    const rows = await VP.api.get('/placement/skills');
    return rows.map(normalizeSkill);
  }

  async function getCourses() {
    const rows = await VP.api.get('/placement/courses');
    return rows.map(normalizeCourse);
  }

  async function upsertRole(roleInput) {
    const reqs = (roleInput.requiredSkills || []).map(s => ({
      skill_id: s.skill_id || s.id || s.name,
      skill_name: s.name || s.skill_name || s.skill_id,
      weight: Number(s.weight) || 10
    }));
    const payload = {
      title: (roleInput.name || roleInput.title || '').trim(),
      company: (roleInput.company || 'Campus Partner').trim(),
      package_lpa: roleInput.package_lpa ? Number(roleInput.package_lpa) : null,
      min_cgpa: roleInput.min_cgpa !== undefined ? Number(roleInput.min_cgpa) : 0.0,
      required_skills: reqs,
      description: (roleInput.description || '').trim(),
      status: roleInput.status === 'Closed' ? 'Closed' : 'Active'
    };
    const doc = roleInput.id
      ? await VP.api.put(`/placement/roles/${encodeURIComponent(roleInput.id)}`, payload)
      : await VP.api.post('/placement/roles', payload);
    return normalizeRole(doc);
  }

  async function deleteRole(id) {
    await VP.api.del(`/placement/roles/${encodeURIComponent(id)}`);
  }

  async function upsertSkill(skillInput) {
    const doc = await VP.api.post('/placement/skills', {
      name: (skillInput.name || '').trim(),
      category: (skillInput.domain || skillInput.category || 'Programming').trim(),
      description: (skillInput.whyItMatters || skillInput.description || '').trim()
    });
    return normalizeSkill(doc);
  }

  async function upsertCourse(courseInput) {
    const skillIds = Array.isArray(courseInput.associatedSkills)
      ? courseInput.associatedSkills
      : String(courseInput.associatedSkills || '').split(',').map(s => s.trim()).filter(Boolean);
    const doc = await VP.api.post('/placement/courses', {
      title: (courseInput.title || '').trim(),
      provider: (courseInput.provider || 'Open Course').trim(),
      url: (courseInput.url || '').trim(),
      duration_hours: Math.max(1, Number(courseInput.hours) || 10),
      skill_ids: skillIds,
      difficulty: courseInput.difficulty || 'Intermediate',
      description: (courseInput.description || '').trim()
    });
    return normalizeCourse(doc);
  }

  async function updateStudentSkills({ skills, completedCourses, cgpa }) {
    const body = { skills: Array.isArray(skills) ? skills : [] };
    if (completedCourses !== undefined) body.completed_courses = completedCourses;
    if (cgpa !== undefined && cgpa !== null && cgpa !== '') body.cgpa = Number(cgpa);
    return VP.api.put('/placement/student-skills', body);
  }

  async function getStudentReadiness(studentUser, overrideRoleId) {
    const [summary, rawRoles] = await Promise.all([
      VP.api.get(
        studentUser && studentUser.id && VP.auth.getCurrentUser()?.role === 'ADMIN'
          ? `/placement/readiness?student_id=${encodeURIComponent(studentUser.id)}`
          : '/placement/readiness'
      ),
      getRoles()
    ]);

    const roles = rawRoles;
    const selectedId = overrideRoleId || (studentUser && studentUser.targetRoleId) || (roles[0] ? roles[0].id : '');
    const role = roles.find(r => r.id === selectedId) || roles[0] || null;
    const breakdown = summary.roles.find(b => b.role_id === (role ? role.id : '')) || summary.roles[0] || null;

    if (!role || !breakdown) {
      return {
        role: null,
        roles,
        score: 0,
        matchedWeight: 0,
        totalWeight: 0,
        matched: [],
        missing: [],
        summary
      };
    }

    const reqWeightByName = {};
    (role.requiredSkills || []).forEach(s => {
      reqWeightByName[String(s.name).toLowerCase()] = Number(s.weight) || 10;
    });

    const matched = (breakdown.matched_skills || []).map(name => ({
      name,
      weight: reqWeightByName[String(name).toLowerCase()] || 10
    }));
    const missing = (breakdown.missing_skills || []).map(name => ({
      name,
      weight: reqWeightByName[String(name).toLowerCase()] || 10
    }));

    return {
      role,
      roles,
      score: Math.round(breakdown.readiness_percent || 0),
      readinessPercent: breakdown.readiness_percent,
      matchedWeight: breakdown.matched_weight,
      totalWeight: breakdown.total_weight,
      cgpaEligible: breakdown.cgpa_eligible,
      matched,
      missing,
      recommendedCourses: (breakdown.recommended_courses || []).map(normalizeCourse),
      summary
    };
  }

  async function filterRecommendedCourses(role, missingSkills) {
    const courses = await getCourses();
    const missingSet = new Set((missingSkills || []).map(m => String(m.name || m || '').trim().toLowerCase()));
    if (!role && missingSet.size === 0) return courses;
    return courses.filter(c => {
      const skillMatch = (c.associatedSkills || []).some(s => missingSet.has(String(s).toLowerCase()));
      return skillMatch;
    });
  }

  global.VP = global.VP || {};
  global.VP.placement = {
    getRoles,
    getSkills,
    getCourses,
    upsertRole,
    deleteRole,
    upsertSkill,
    upsertCourse,
    updateStudentSkills,
    getStudentReadiness,
    filterRecommendedCourses
  };
})(window);
