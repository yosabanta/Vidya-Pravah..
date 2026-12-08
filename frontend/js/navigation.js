/* VidyaPravah — Centralized 8-Role Navigation & Application Shell (FastAPI Integrated) */
(function (global) {
  'use strict';

  const ROLE_NAV = {
    STUDENT: [
      { section: 'Campus Modules' },
      { id: 'dashboard', label: 'Dashboard', icon: 'dashboard', path: 'pages/student/dashboard.html' },
      { id: 'complaints', label: 'Complaints & Requests', icon: 'support_agent', path: 'pages/student/my-complaints.html' },
      { id: 'gate-pass', label: 'Hostel Gate Pass', icon: 'qr_code_2', path: 'pages/student/my-gate-passes.html' },
      { id: 'placement', label: 'Placement Readiness', icon: 'insights', path: 'pages/student/placement-readiness.html' },
      { id: 'attendance', label: 'Face Attendance', icon: 'face', path: 'pages/student/attendance-history.html' },
      { id: 'notices', label: 'Notices Feed', icon: 'campaign', path: 'pages/student/notice-feed.html' },
      { id: 'materials', label: 'Study Materials', icon: 'menu_book', path: 'pages/student/study-materials.html' },
      { id: 'help-a-friend', label: 'Help-a-Friend', icon: 'diversity_3', path: 'pages/student/help-a-friend.html' },
      { section: 'Account' },
      { id: 'notifications', label: 'Notifications', icon: 'notifications', path: 'pages/student/notifications.html' },
      { id: 'activity', label: 'Activity History', icon: 'history', path: 'pages/student/activity-history.html' },
      { id: 'profile', label: 'Profile & Privacy', icon: 'person', path: 'pages/auth/student-profile.html' }
    ],
    ADMIN: [
      { section: 'Control Tower' },
      { id: 'dashboard', label: 'Control Tower', icon: 'monitoring', path: 'pages/admin/dashboard.html' },
      { id: 'complaints', label: 'Complaint Management', icon: 'support_agent', path: 'pages/admin/complaints.html' },
      { id: 'sla', label: 'SLA Monitoring', icon: 'speed', path: 'pages/admin/sla-monitoring.html' },
      { id: 'users', label: 'User Management', icon: 'manage_accounts', path: 'pages/admin/users.html' },
      { id: 'notices', label: 'Notices & Materials', icon: 'campaign', path: 'pages/admin/notices-materials.html' },
      { section: 'Placement Management' },
      { id: 'cohort', label: 'Cohort Readiness', icon: 'groups', path: 'pages/admin/cohort-readiness.html' },
      { id: 'job-roles', label: 'Job Roles', icon: 'work', path: 'pages/admin/job-roles.html' },
      { id: 'skills', label: 'Skills Catalog', icon: 'psychology', path: 'pages/admin/skills.html' },
      { id: 'courses', label: 'Courses Catalog', icon: 'school', path: 'pages/admin/courses.html' }
    ],
    WARDEN: [
      { section: 'Hostel Gate Pass' },
      { id: 'dashboard', label: 'Warden Dashboard', icon: 'dashboard', path: 'pages/warden/dashboard.html' },
      { id: 'review', label: 'Review Requests', icon: 'pending_actions', path: 'pages/warden/review-request.html' }
    ],
    HOSTEL_FACULTY: [
      { section: 'Hostel Operations' },
      { id: 'dashboard', label: 'Dashboard', icon: 'dashboard', path: 'pages/hostel-faculty/dashboard.html' },
      { id: 'requests', label: 'Assigned Hostel Requests', icon: 'assignment', path: 'pages/hostel-faculty/requests.html' }
    ],
    TEACHER: [
      { section: 'Attendance' },
      { id: 'dashboard', label: 'Teacher Overview', icon: 'dashboard', path: 'pages/teacher/dashboard.html' },
      { id: 'create-session', label: 'Create Session', icon: 'add_circle', path: 'pages/teacher/create-session.html' },
      { id: 'live-monitoring', label: 'Live Monitoring', icon: 'sensors', path: 'pages/teacher/live-monitoring.html' },
      { id: 'final-report', label: 'Final Reports', icon: 'summarize', path: 'pages/teacher/final-report.html' },
      { section: 'Communication' },
      { id: 'notices', label: 'Notice Management', icon: 'campaign', path: 'pages/teacher/notices.html' },
      { id: 'materials', label: 'Study Materials', icon: 'menu_book', path: 'pages/teacher/materials.html' }
    ],
    LAB_ASSISTANT: [
      { section: 'Laboratory Support' },
      { id: 'dashboard', label: 'Lab Dashboard', icon: 'dashboard', path: 'pages/lab-assistant/dashboard.html' },
      { id: 'requests', label: 'Assigned Lab Requests', icon: 'biotech', path: 'pages/lab-assistant/requests.html' },
      { section: 'Assigned Attendance' },
      { id: 'live-monitoring', label: 'Assigned Attendance QR', icon: 'qr_code_2', path: 'pages/teacher/live-qr.html' }
    ],
    STAFF: [
      { section: 'Operations' },
      { id: 'dashboard', label: 'Staff Dashboard', icon: 'dashboard', path: 'pages/staff/dashboard.html' },
      { id: 'tasks', label: 'Assigned Tasks', icon: 'task_alt', path: 'pages/staff/assigned-tasks.html' },
      { id: 'complaints', label: 'Assigned Complaints', icon: 'assignment_ind', path: 'pages/staff/assigned-complaints.html' }
    ],
    GUARD: [
      { section: 'Main Gate Security' },
      { id: 'dashboard', label: 'Guard Dashboard', icon: 'dashboard', path: 'pages/guard/dashboard.html' },
      { id: 'scanner', label: 'QR Scanner', icon: 'qr_code_scanner', path: 'pages/guard/qr-scanner.html' },
      { id: 'history', label: 'Verification History', icon: 'history', path: 'pages/guard/history.html' }
    ]
  };

  function toggleMobileSidebar(open) {
    const sidebar = document.getElementById('app-sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle('is-open', open);
    backdrop.classList.toggle('is-open', open);
  }

  function toggleDesktopSidebar() {
    const sidebar = document.getElementById('app-sidebar');
    const icon = document.getElementById('collapse-icon');
    if (!sidebar) return;
    const collapsed = sidebar.classList.toggle('is-collapsed');
    if (icon) icon.textContent = collapsed ? 'chevron_right' : 'chevron_left';
  }

  async function mountShell({ title, activeNav, allowedRoles, breadcrumb, headerActionsHtml }) {
    const user = await VP.auth.requireRole(allowedRoles);
    if (!user) return null;

    const navItems = ROLE_NAV[user.role] || [];
    const initials = VP.auth.getInitials(user.fullName);
    const roleLabel = VP.auth.ROLE_LABELS[user.role] || user.role;
    const esc = VP.ui.escapeHtml;

    let unreadCount = 0;
    if (user.role === 'STUDENT') {
      try {
        const notifications = await VP.api.get('/dashboards/notifications');
        unreadCount = notifications.filter(n => !n.read).length;
      } catch (e) {
        unreadCount = 0;
      }
    }

    const navHtml = navItems.map(item => {
      if (item.section) {
        return `<span class="sidebar-label nav-section-label">${esc(item.section)}</span>`;
      }
      const active = item.id === activeNav ? 'is-active' : '';
      const href = VP.router.resolvePath(item.path);
      return `
        <a href="${href}" class="nav-link ${active}" ${active ? 'aria-current="page"' : ''}>
          <span class="nav-link-inner">
            <span class="material-symbols-outlined nav-icon" style="font-size:20px;" aria-hidden="true">${esc(item.icon)}</span>
            <span class="sidebar-label">${esc(item.label)}</span>
          </span>
        </a>
      `;
    }).join('');

    const subId = user.rollNumber || user.employeeId || user.role;
    const extraMeta = user.role === 'STUDENT'
      ? (user.studentType === 'HOSTELER' ? `${subId} · ${user.hostel || 'H1'}` : `${subId} · Day Scholar`)
      : `${user.role} · ${user.department || 'Campus'}`;

    const breadcrumbHtml = breadcrumb
      ? `<a href="${VP.router.resolvePath(breadcrumb.path)}" class="breadcrumb-link">
           <span class="material-symbols-outlined" style="font-size:17px;">arrow_back</span>
           <span>${esc(breadcrumb.label)}</span>
         </a>
         <span class="text-muted">/</span>`
      : '';

    const profileHref = user.role === 'STUDENT'
      ? VP.router.resolvePath('pages/auth/student-profile.html')
      : VP.auth.getDashboardUrl(user.role);

    const shellContainer = document.getElementById('app-shell');
    if (!shellContainer) return user;

    const mainEl = shellContainer.querySelector('main');

    const wrapper = document.createElement('div');
    wrapper.className = 'app-shell';
    wrapper.innerHTML = `
      <div id="sidebar-backdrop" class="sidebar-backdrop" aria-hidden="true"></div>
      <aside id="app-sidebar" class="app-sidebar" aria-label="Primary Navigation">
        <div class="sidebar-top">
          <div class="sidebar-brand-row">
            <a href="${VP.auth.getDashboardUrl(user.role)}" class="brand-lockup">
              <div class="brand-icon"><span class="material-symbols-outlined" style="font-size:20px;">hub</span></div>
              <div class="flex flex-col min-w-0 sidebar-label">
                <span class="headline-sm text-main truncate">VidyaPravah</span>
                <span class="label-sm text-muted truncate">${esc(roleLabel)}</span>
              </div>
            </a>
            <button type="button" id="desktop-collapse-btn" aria-label="Collapse sidebar" class="btn-icon desktop-only">
              <span id="collapse-icon" class="material-symbols-outlined" style="font-size:18px;">chevron_left</span>
            </button>
            <button type="button" id="mobile-close-btn" aria-label="Close navigation menu" class="btn-icon mobile-only">
              <span class="material-symbols-outlined" style="font-size:18px;">close</span>
            </button>
          </div>
          <nav class="sidebar-nav" aria-label="Module Navigation">${navHtml}</nav>
        </div>
        <div class="sidebar-footer">
          <div class="sidebar-user-card">
            <div class="avatar-circle">${esc(initials)}</div>
            <div class="flex flex-col min-w-0 sidebar-label">
              <span class="label-md text-main truncate">${esc(user.fullName)}</span>
              <span class="mono-sm text-muted truncate">${esc(extraMeta)}</span>
            </div>
          </div>
          <button type="button" id="sidebar-logout-btn" class="btn btn-ghost btn-sm w-full sidebar-label">
            <span class="material-symbols-outlined" style="font-size:16px;">logout</span>
            <span>Sign Out</span>
          </button>
        </div>
      </aside>
      <div class="app-main-col" id="vp-main-col">
        <div class="proto-notice">
          <span><strong class="text-secondary">FastAPI + MongoDB Atlas</strong> — Persistent backend active.</span>
          <a href="${VP.router.resolvePath('index.html')}" class="text-secondary label-md">Portal Home</a>
        </div>
        <header class="app-header">
          <div class="header-left">
            <button type="button" id="mobile-open-btn" aria-label="Open navigation menu" class="btn-icon mobile-only">
              <span class="material-symbols-outlined" style="font-size:20px;">menu</span>
            </button>
            ${breadcrumbHtml}
            <h1 class="headline-md text-main truncate">${esc(title)}</h1>
          </div>
          <div class="header-right">
            ${headerActionsHtml || ''}
            ${user.role === 'STUDENT' ? `
              <a href="${VP.router.resolvePath('pages/student/notifications.html')}" class="btn-icon" aria-label="Notifications">
                <span class="material-symbols-outlined" style="font-size:20px;">notifications</span>
                ${unreadCount ? `<span style="position:absolute;top:7px;right:7px;width:8px;height:8px;border-radius:9999px;background:var(--color-primary);"></span>` : ''}
              </a>
            ` : ''}
            <div class="dropdown-wrap">
              <button type="button" id="profile-menu-btn" class="btn btn-secondary btn-sm" aria-expanded="false" aria-haspopup="true">
                <span class="avatar-circle" style="width:24px;height:24px;font-size:10px;">${esc(initials)}</span>
                <span class="header-user-name">${esc(user.fullName)}</span>
                <span class="material-symbols-outlined" style="font-size:16px;">expand_more</span>
              </button>
              <div id="profile-dropdown" class="dropdown-menu hidden" role="menu">
                <div style="padding:8px 10px;border-bottom:1px solid var(--border-color);margin-bottom:4px;">
                  <div class="label-md text-main truncate">${esc(user.fullName)}</div>
                  <div class="mono-sm text-muted truncate">${esc(user.role)}</div>
                </div>
                <a href="${profileHref}" class="dropdown-item" role="menuitem">
                  <span class="material-symbols-outlined" style="font-size:16px;">person</span>
                  <span>${user.role === 'STUDENT' ? 'Profile & Privacy' : 'Role Dashboard'}</span>
                </a>
                <a href="${VP.router.resolvePath('pages/auth/login.html')}" class="dropdown-item" role="menuitem">
                  <span class="material-symbols-outlined" style="font-size:16px;">swap_horiz</span>
                  <span>Switch Account</span>
                </a>
                <button type="button" id="dropdown-logout-btn" class="dropdown-item text-danger" role="menuitem">
                  <span class="material-symbols-outlined" style="font-size:16px;">logout</span>
                  <span>Sign Out</span>
                </button>
              </div>
            </div>
          </div>
        </header>
      </div>
    `;

    shellContainer.innerHTML = '';
    shellContainer.appendChild(wrapper);
    const mainCol = document.getElementById('vp-main-col');
    if (mainEl) {
      mainEl.classList.add('app-content');
      mainCol.appendChild(mainEl);
    }

    document.getElementById('mobile-open-btn')?.addEventListener('click', () => toggleMobileSidebar(true));
    document.getElementById('mobile-close-btn')?.addEventListener('click', () => toggleMobileSidebar(false));
    document.getElementById('sidebar-backdrop')?.addEventListener('click', () => toggleMobileSidebar(false));
    document.getElementById('desktop-collapse-btn')?.addEventListener('click', toggleDesktopSidebar);
    document.getElementById('sidebar-logout-btn')?.addEventListener('click', () => VP.auth.logout());
    document.getElementById('dropdown-logout-btn')?.addEventListener('click', () => VP.auth.logout());

    const profileBtn = document.getElementById('profile-menu-btn');
    const dropdown = document.getElementById('profile-dropdown');
    profileBtn?.addEventListener('click', (e) => {
      e.stopPropagation();
      const isHidden = dropdown.classList.toggle('hidden');
      profileBtn.setAttribute('aria-expanded', String(!isHidden));
    });
    document.addEventListener('click', () => {
      if (dropdown && !dropdown.classList.contains('hidden')) {
        dropdown.classList.add('hidden');
        profileBtn?.setAttribute('aria-expanded', 'false');
      }
    });

    return user;
  }

  global.VP = global.VP || {};
  global.VP.nav = {
    ROLE_NAV,
    mountShell,
    toggleMobileSidebar,
    toggleDesktopSidebar
  };
})(window);
