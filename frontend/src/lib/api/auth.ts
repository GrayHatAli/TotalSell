import { apiRequest, type TokenPair } from './client';

export interface UserResponse {
	id: number;
	email: string;
	is_active: boolean;
	is_admin: boolean;
}

export async function loginRequest(email: string, password: string): Promise<TokenPair> {
	const body = await apiRequest<TokenPair>('/auth/login', {
		method: 'POST',
		body: JSON.stringify({ email, password })
	});
	if (!body.data) throw new Error('Login failed: no data returned');
	return body.data;
}

export async function logoutRequest(refreshToken: string): Promise<void> {
	await apiRequest('/auth/logout', {
		method: 'POST',
		body: JSON.stringify({ refresh_token: refreshToken })
	});
}

export async function fetchMe(): Promise<UserResponse> {
	const body = await apiRequest<UserResponse>('/auth/me');
	if (!body.data) throw new Error('Failed to fetch user');
	return body.data;
}

export async function listUsers(): Promise<UserResponse[]> {
	const body = await apiRequest<UserResponse[]>('/auth/users');
	return body.data ?? [];
}

export async function createUser(payload: {
	email: string;
	password: string;
	is_admin: boolean;
}): Promise<UserResponse> {
	const body = await apiRequest<UserResponse>('/auth/users', {
		method: 'POST',
		body: JSON.stringify(payload)
	});
	if (!body.data) throw new Error('Failed to create user');
	return body.data;
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
	await apiRequest('/auth/me/password', {
		method: 'POST',
		body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
	});
}
