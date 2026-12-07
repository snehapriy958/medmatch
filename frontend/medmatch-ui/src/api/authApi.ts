import { apiClient, authApiClient } from "./axios";
import type {
  LoginRequest,
  LoginResponse,
  CurrentUser,
  ProfileUpdateRequest,
  CreateUserRequest,
  HospitalSummary,
} from "../types/auth";

export async function login(
  payload: LoginRequest
): Promise<LoginResponse> {
  const { data } = await authApiClient.post<LoginResponse>(
    "/login",
    payload
  );

  return data;
}

export async function getCurrentUser(): Promise<CurrentUser> {
  const { data } = await authApiClient.get<CurrentUser>(
    "/users/me"
  );

  return data;
}

export async function updateCurrentUser(
  payload: ProfileUpdateRequest
): Promise<CurrentUser> {
  const { data } = await authApiClient.put<CurrentUser>(
    "/users/me",
    payload
  );

  return data;
}

export async function listUsersByHospital(
  hospitalId: string
): Promise<CurrentUser[]> {
  const { data } = await authApiClient.get<CurrentUser[]>(
    `/users/hospital/${hospitalId}`
  );

  return data;
}

export async function createHospitalUser(
  payload: CreateUserRequest
): Promise<CurrentUser> {
  const { data } = await authApiClient.post<CurrentUser>(
    "/users",
    payload
  );

  return data;
}

export async function deleteHospitalUser(userId: string): Promise<void> {
  await authApiClient.delete(`/users/${userId}`);
}

export async function listHospitals(): Promise<HospitalSummary[]> {
  const { data } = await apiClient.get<HospitalSummary[]>("/hospitals");
  return data;
}

export async function getHospitalById(
  hospitalId: string
): Promise<HospitalSummary> {
  const { data } = await apiClient.get<HospitalSummary>(
    `/hospitals/${hospitalId}`
  );
  return data;
}