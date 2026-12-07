import { z } from 'zod'

import { api } from '@/fsd/shared/api/http'

import { type ApiKey, apiKeySchema, type CreatedApiKey, createdApiKeySchema } from '../model/types'

export async function listApiKeys(): Promise<ApiKey[]> {
  const response = await api.get('api-keys').json()
  return z.array(apiKeySchema).parse(response)
}

export async function createApiKey(
  name: string,
  scopes: Array<'read' | 'write'>,
): Promise<CreatedApiKey> {
  const response = await api.post('api-keys', { json: { name, scopes } }).json()
  return createdApiKeySchema.parse(response)
}

export async function revokeApiKey(id: string): Promise<void> {
  await api.delete(`api-keys/${id}`)
}
