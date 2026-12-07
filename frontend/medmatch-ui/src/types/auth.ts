export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
}

export type UserRole =
  | "SYSTEM_ADMIN"
  | "HOSPITAL_ADMIN"
  | "RESEARCH_COORDINATOR"
  | "PHYSICIAN"
  | "TRIAL_SPONSOR"
  | "PATIENT";

export interface CurrentUser {
  id: string;
  firstName: string;
  lastName: string;
  email: string;
  phone: string;
  role: UserRole;
  hospitalId: string;
  status: string;
  enabled: boolean;
}

export interface ProfileUpdateRequest {
  firstName: string;
  lastName: string;
  phone?: string;
  currentPassword?: string;
  newPassword?: string;
}

export interface CreateUserRequest {
  firstName: string;
  lastName: string;
  email: string;
  password: string;
  phone?: string;
  hospitalId: string;
  role: UserRole;
}

export interface HospitalSummary {
  id: string;
  code: string;
  name: string;
  address: string | null;
  active: boolean;
}