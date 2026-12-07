import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { createApiKey, listApiKeys } from '@/fsd/entities/api-key/api/api-key-api'
import { ApiKeysPage } from '@/fsd/pages/api-keys/api-keys-page'

vi.mock('@/fsd/entities/api-key/api/api-key-api', () => ({
  createApiKey: vi.fn(),
  listApiKeys: vi.fn(),
  revokeApiKey: vi.fn(),
}))

describe('ApiKeysPage', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows a new key once and removes it from the page without storing it', async () => {
    const user = userEvent.setup()
    const rawKey = 'sd_one-time-ui-test-key'
    vi.mocked(listApiKeys).mockResolvedValue([])
    vi.mocked(createApiKey).mockResolvedValue({
      id: '00000000-0000-4000-8000-000000000001',
      name: 'Local MCP',
      prefix: rawKey.slice(0, 12),
      scopes: ['read', 'write'],
      created_at: new Date().toISOString(),
      last_used_at: null,
      revoked_at: null,
      key: rawKey,
    })
    const storage = vi.spyOn(Storage.prototype, 'setItem')
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={queryClient}>
        <ApiKeysPage />
      </QueryClientProvider>,
    )

    await user.type(screen.getByLabelText('Название'), 'Local MCP')
    await user.click(screen.getByRole('button', { name: 'Создать' }))
    expect(await screen.findByText(rawKey)).toBeVisible()
    expect(storage).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Я сохранил ключ' }))
    expect(screen.queryByText(rawKey)).not.toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(storage).not.toHaveBeenCalled()
  })
})
