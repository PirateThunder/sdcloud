import { ArrowRight, BookOpen, KeyRound, Terminal } from 'lucide-react'
import Link from 'next/link'

import { Button } from '@/fsd/shared/ui/button'
import { Card } from '@/fsd/shared/ui/card'
import { Logo } from '@/fsd/shared/ui/logo'

const curlExample = `curl -N https://api.sdcloudai.fun/public/v1/models:generate \\
  -H "X-API-Key: $SDCLOUD_API_KEY" \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -H "Content-Type: application/json" \\
  -d '{"description":"Create a Lorenz system with sigma=10, rho=28 and beta=8/3"}'`

const mcpConfig = `{
  "mcpServers": {
    "sdcloud": {
      "command": "node",
      "args": ["/home/YOUR_USER/.sdcloud/mcp/index.js"],
      "env": { "SDCLOUD_API_KEY": "your-api-key" }
    }
  }
}`

export function DevelopersPage() {
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex h-18 max-w-5xl items-center justify-between px-5">
        <Logo />
        <Button render={<Link href="/api-keys" />} nativeButton={false} variant="outline">
          <KeyRound /> Получить API-ключ
        </Button>
      </header>
      <main className="mx-auto max-w-5xl px-5 pb-20">
        <section className="py-12 sm:py-16">
          <p className="text-sm font-medium text-primary">sdCloud для разработчиков и агентов</p>
          <h1 className="mt-4 max-w-3xl text-4xl font-semibold tracking-tight sm:text-5xl">
            Системная динамика через REST и MCP
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-7 text-muted-foreground">
            Создавайте модели из текста, задавайте вопросы, сохраняйте изменения в новых версиях,
            запускайте симуляции и экспортируйте Python, Vensim или XMILE.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Button render={<Link href="/api-keys" />} nativeButton={false}>
              Создать ключ <ArrowRight />
            </Button>
            <Button
              nativeButton={false}
              render={
                <a href="https://api.sdcloudai.fun/public/v1/docs" target="_blank" rel="noreferrer">
                  <BookOpen /> API reference
                </a>
              }
              variant="outline"
            />
          </div>
        </section>

        <div className="grid gap-5 lg:grid-cols-2">
          <Card className="p-6">
            <Terminal className="mb-4 size-5 text-primary" />
            <h2 className="text-xl font-semibold">1. Первая модель через REST</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Задайте ключ через environment или secret store. POST возвращает Generation со
              <code> status_url</code>; опрашивайте его до <code>done</code> или <code>error</code>.
            </p>
            <pre className="mt-5 overflow-x-auto rounded-lg bg-muted p-4 text-xs leading-6">
              <code>{curlExample}</code>
            </pre>
            <p className="mt-4 text-xs leading-5 text-muted-foreground">
              Не повторяйте POST при timeout ожидания. Тот же Idempotency-Key и тот же запрос
              возвращают исходную операцию; другой payload с этим ключом даёт 409.
            </p>
          </Card>

          <Card className="p-6">
            <KeyRound className="mb-4 size-5 text-primary" />
            <h2 className="text-xl font-semibold">2. MCP и agent skill</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Установка не требует sudo и использует зафиксированный lockfile. Для Claude Code
              сервер регистрируется только при явно переданном ключе.
            </p>
            <pre className="mt-5 overflow-x-auto rounded-lg bg-muted p-4 text-xs leading-6">
              <code>curl -fsSL https://sdcloudai.fun/install.sh | bash</code>
            </pre>
            <pre className="mt-3 overflow-x-auto rounded-lg bg-muted p-4 text-xs leading-6">
              <code>{mcpConfig}</code>
            </pre>
          </Card>
        </div>

        <section className="mt-10 grid gap-4 sm:grid-cols-3">
          <Card className="p-5">
            <h2 className="font-semibold">Вопрос без правок</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Используйте <code>mode: answer</code> в сообщении беседы. Новая версия не создаётся.
            </p>
          </Card>
          <Card className="p-5">
            <h2 className="font-semibold">Изменение модели</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              <code>mode: update</code> создаёт новую неизменяемую версию либо возвращает ошибку.
              Сравнивайте canonical documents.
            </p>
          </Card>
          <Card className="p-5">
            <h2 className="font-semibold">Проверенные вычисления</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Facts и numerical equilibria читают canonical AST. Найденные равновесия — локальные
              кандидаты, а не доказательство глобального поведения.
            </p>
          </Card>
        </section>

        <section className="mt-10 rounded-xl border border-border bg-card p-6 text-sm leading-7 text-muted-foreground">
          <h2 className="font-semibold text-foreground">Лимиты и безопасность</h2>
          <p className="mt-2">
            До 5 активных ключей; 20 mutating POST/мин и 120 GET/мин на ключ; до 2 активных
            generations и 4 simulations на пользователя. Сохраняются существующие почасовые лимиты.
            Актуальные значения доступны через <code>GET /me</code>. Внешние клиенты не получают
            доступ к generation_core и его внутреннему ключу.
          </p>
          <p className="mt-3">
            Не вставляйте секрет прямо в командную строку без необходимости: она может попасть в
            shell history. Полный ключ не сохраняется в localStorage и не включается в аналитику.
          </p>
        </section>
      </main>
    </div>
  )
}
