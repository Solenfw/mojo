/**
 * The admin portal. Every endpoint needs an account with the admin role; the server answers 403 otherwise.
 */
import { api, unwrap } from '@/lib/api-client';
import type {
  AdminContentData,
  AdminOverviewData,
  AdminUserDetail,
  AdminUserListData,
  UpdateUserRequest,
} from '@/types/api.generated';

export const getAdminOverview = async (): Promise<AdminOverviewData> =>
  unwrap(await api.GET('/api/v1/admin/overview'), 'Unable to load the overview.').data;

export const listAdminUsers = async (query: {
  search?: string;
  page?: number;
  pageSize?: number;
}): Promise<AdminUserListData> =>
  unwrap(await api.GET('/api/v1/admin/users', { params: { query } }), 'Unable to load accounts.').data;

export const getAdminUser = async (userId: number): Promise<AdminUserDetail> =>
  unwrap(
    await api.GET('/api/v1/admin/users/{user_id}', { params: { path: { user_id: userId } } }),
    'Unable to load this account.',
  ).data;

export const updateAdminUser = async (userId: number, body: UpdateUserRequest): Promise<AdminUserDetail> =>
  unwrap(
    await api.PATCH('/api/v1/admin/users/{user_id}', { params: { path: { user_id: userId } }, body }),
    'Unable to update this account.',
  ).data;

export const getAdminContent = async (): Promise<AdminContentData> =>
  unwrap(await api.GET('/api/v1/admin/content'), 'Unable to load the content summary.').data;
