'use client'

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Copy, ExternalLink, KeyRound, Plus, Trash2, X } from 'lucide-react'
import Link from 'next/link'
import { useState } from 'react'

import { createApiKey, listApiKeys, revokeApiKey } from '@/fsd/entities/api-key/api/api-key-api'
import type { CreatedApiKey } from '@/fsd/entities/api-key/model/types'
import { formatDate } from '@/fsd/shared/lib/utils'
import { Badge } from '@/fsd/shared/ui/badge'
import { Button } from '@/fsd/shared/ui/button'
import { Card } from '@/fsd/shared/ui/card'
import { EmptyState } from '@/fsd/shared/ui/empty-state'
import { Input } from '@/fsd/shared/ui/input'
import { Select } from '@/fsd/shared/ui/select'
import { Spinner } from '@/fsd/shared/ui/spinner'

export function ApiKeysPage() {
  const queryClient = useQueryClient()
  const keys = useQuery({ queryKey: ['api-keys'], queryFn: listApiKeys })
  const [name, setName] = useState('')
  const [access, setAccess] = useState<'read' | 'write'>('write')
  const [created, setCreated] = useState<CreatedApiKey | null>(null)
  const [confirmId, setConfirmId] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [copyFailed, setCopyFailed] = useState(false)
  const create = useMutation({
    mutationFn: () => createApiKey(name.trim(), access === 'write' ? ['read', 'write'] : ['read']),
    onSuccess: async (key) => {
      setName('')
      setCopied(false)
      setCopyFailed(false)
      setCreated(key)
      await queryClient.invalidateQueries({ queryKey: ['api-keys'] })
    },
  })
  const revoke = useMutation({
    mutationFn: revokeApiKey,
    onSuccess: async () => {
      setConfirmId(null)
      await queryClient.invalidateQueries({ queryKey: ['api-keys'] })
    },
  })

  async function copyKey() {
    if (!created) return
    try {
      await navigator.clipboard.writeText(created.key)
      setCopied(true)
      setCopyFailed(false)
    } catch {
      setCopyFailed(true)
    }
  }

  return (
    <div className="mx-auto max-w-5xl p-4 sm:p-8">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">API-ключи</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            Отдельный доступ для REST, MCP и агентов. Ключ показывается только один раз; в sdCloud
            хранится лишь его SHA-256.
          </p>
        </div>
        <Button render={<Link href="/developers" />} nativeButton={false} variant="outline">
          Quickstart <ExternalLink />
        </Button>
      </div>

      <Card className="mb-6 p-5">
        <h2 className="font-medium">Новый ключ</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Можно создать до пяти активных ключей, например отдельно для MCP и серверной интеграции.
        </p>
        <form
          className="mt-5 grid gap-3 sm:grid-cols-[1fr_220px_auto] sm:items-end"
          onSubmit={(event) => {
            event.preventDefault()
            if (name.trim()) create.mutate()
          }}
        >
          <label className="grid gap-2 text-sm" htmlFor="api-key-name">
            Название
            <Input
              id="api-key-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Локальный MCP"
              minLength={1}
              maxLength={100}
              required
            />
          </label>
          <label className="grid gap-2 text-sm" htmlFor="api-key-access">
            Права
            <Select
              id="api-key-access"
              className="w-full"
              value={access}
              onChange={(event) => setAccess(event.target.value as 'read' | 'write')}
            >
              <option value="write">Read + write</option>
              <option value="read">Только read</option>
            </Select>
          </label>
          <Button type="submit" disabled={!name.trim() || create.isPending}>
            <Plus /> {create.isPending ? 'Создание…' : 'Создать'}
          </Button>
        </form>
        {create.isError && <p className="mt-3 text-sm text-destructive">{create.error.message}</p>}
      </Card>

      {keys.isPending ? (
        <div className="grid min-h-48 place-items-center">
          <Spinner />
        </div>
      ) : keys.isError ? (
        <Card className="p-6 text-sm text-destructive">Не удалось загрузить ключи</Card>
      ) : keys.data?.length === 0 ? (
        <EmptyState
          icon={KeyRound}
          title="Ключей пока нет"
          description="Создайте read-ключ для чтения или read + write для генерации и симуляций."
        />
      ) : (
        <div className="space-y-3">
          {keys.data?.map((key) => (
            <Card key={key.id} className="flex flex-wrap items-center gap-4 p-4">
              <div className="grid size-10 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">
                <KeyRound className="size-5" />
              </div>
              <div className="min-w-40 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-medium">{key.name}</h2>
                  <Badge>{key.scopes.includes('write') ? 'read + write' : 'read'}</Badge>
                  {key.revoked_at && <Badge className="text-destructive">Отозван</Badge>}
                </div>
                <div className="mt-1 font-mono text-xs text-muted-foreground">{key.prefix}…</div>
              </div>
              <div className="text-xs leading-5 text-muted-foreground">
                <div>Создан {formatDate(key.created_at)}</div>
                <div>
                  {key.last_used_at
                    ? `Использован ${formatDate(key.last_used_at)}`
                    : 'Ещё не использовался'}
                </div>
              </div>
              {!key.revoked_at &&
                (confirmId === key.id ? (
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground">Отозвать навсегда?</span>
                    <Button
                      variant="destructive"
                      size="sm"
                      disabled={revoke.isPending}
                      onClick={() => revoke.mutate(key.id)}
                    >
                      Отозвать
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setConfirmId(null)}>
                      Отмена
                    </Button>
                  </div>
                ) : (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() => setConfirmId(key.id)}
                    aria-label={`Отозвать ${key.name}`}
                  >
                    <Trash2 />
                  </Button>
                ))}
            </Card>
          ))}
          {revoke.isError && <p className="text-sm text-destructive">{revoke.error.message}</p>}
        </div>
      )}

      {created && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-4">
          <Card
            className="w-full max-w-lg p-6 shadow-xl"
            role="dialog"
            aria-modal="true"
            aria-labelledby="created-key-title"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="created-key-title" className="text-lg font-semibold">
                  Сохраните ключ сейчас
                </h2>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">
                  После закрытия окна полный ключ будет удалён из страницы. Восстановить его нельзя,
                  но можно создать новый.
                </p>
              </div>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => setCreated(null)}
                aria-label="Закрыть и удалить ключ со страницы"
              >
                <X />
              </Button>
            </div>
            <code className="mt-5 block overflow-x-auto rounded-lg bg-muted p-4 font-mono text-sm break-all select-all">
              {created.key}
            </code>
            {copyFailed && (
              <p className="mt-2 text-xs text-muted-foreground">
                Буфер обмена недоступен — выделите и скопируйте ключ вручную.
              </p>
            )}
            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <Button variant="outline" onClick={copyKey}>
                {copied ? <Check /> : <Copy />} {copied ? 'Скопировано' : 'Скопировать'}
              </Button>
              <Button onClick={() => setCreated(null)}>Я сохранил ключ</Button>
            </div>
            <p className="mt-4 text-xs leading-5 text-muted-foreground">
              Не помещайте ключ в код, shell history или репозиторий. Используйте переменную
              окружения <code>SDCLOUD_API_KEY</code> либо secret store агента.
            </p>
          </Card>
        </div>
      )}
    </div>
  )
}
