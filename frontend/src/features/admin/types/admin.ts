export interface AdminPermissions {
  can_access_admin_panel: boolean;
  can_manage_groups_and_permissions: boolean;
  is_superuser: boolean;
}

export interface AdminSession {
  id: string;
  full_name: string;
  email: string;
  is_staff: boolean;
  is_superuser: boolean;
  is_active: boolean;
  is_email_verified: boolean;
  permissions: AdminPermissions;
}

export interface AdminNavItem {
  id: string;
  label: string;
  path?: string;
  available: boolean;
  plannedSprint?: string;
}
