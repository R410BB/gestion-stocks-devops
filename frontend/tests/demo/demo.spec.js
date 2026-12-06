import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const local = fileURLToPath(new URL('../../../.local/demo/', import.meta.url))
const settings = JSON.parse(fs.readFileSync(path.join(local, 'credentials.json'), 'utf8'))
if (settings.project !== 'stockpilot-demo' || settings.port !== 18081) throw new Error('Cible autre que la démonstration')
fs.mkdirSync(path.join(local, 'screenshots'), { recursive: true })

for (const role of ['ADMIN', 'GESTIONNAIRE', 'LECTEUR']) {
  test('démonstration réelle : ' + role, async ({ context, page }) => {
    const user = settings.users.find(u => u.role === role)
    let token = await (await context.request.get('/api/auth/csrf')).json()
    let login
    for (let attempt = 0; attempt < 12; attempt++) {
      login = await context.request.post('/api/auth/login', {
        headers: { [token.headerName]: token.token },
        form: { username: user.username, password: user.password },
      })
      if (login.status() !== 429) break
      await page.waitForTimeout(6500)
    }
    expect(login.status()).toBe(200)
    await page.goto('/')
    await expect(page.getByText('Produits actifs', { exact: true })).toBeVisible()
    await expect(page.locator('.stat-card').first()).toContainText('25')
    await expect(page.locator('.category-chart > div')).toHaveCount(5)
    await expect(page.locator('.bar-group')).toHaveCount(14)
    await expect(page.getByRole('link', { name: 'Administration', exact: true })).toHaveCount(role === 'ADMIN' ? 1 : 0)
    const amount = page.locator('.stat-money')
    await expect(amount).toContainText('MAD')
    expect(await amount.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
    if (role === 'ADMIN') {
      await page.screenshot({ path: path.join(local, 'screenshots', 'dashboard.png'), fullPage: true })
      await page.setViewportSize({ width: 390, height: 844 })
      expect(await amount.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
      await page.screenshot({ path: path.join(local, 'screenshots', 'dashboard-mobile.png'), fullPage: true })
      await page.setViewportSize({ width: 1280, height: 720 })
    }

    await page.getByRole('link', { name: 'Produits', exact: true }).click()
    await expect(page.getByRole('row')).toHaveCount(16)
    await expect(page.getByRole('button', { name: 'Ajouter un produit' })).toHaveCount(role === 'LECTEUR' ? 0 : 1)
    await page.getByRole('combobox', { name: 'Filtrer par catégorie' }).selectOption({ label: 'Réseau' })
    await page.getByRole('combobox', { name: 'Filtrer par statut' }).selectOption('FAIBLE')
    await expect(page.getByRole('row')).toHaveCount(2)
    await expect(page.getByRole('table')).toContainText('DEMO-RES-004')
    await expect(page.getByRole('table')).toContainText('Stock faible')
    await expect(page.getByRole('button', { name: '− Sortie' })).toHaveCount(role === 'LECTEUR' ? 0 : 1)
    const downloadEvent = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Exporter CSV' }).click()
    const download = await downloadEvent
    const exportPath = path.join(local, 'export-' + role.toLowerCase() + '.csv')
    await download.saveAs(exportPath)
    const csv = fs.readFileSync(exportPath, 'utf8')
    expect(csv).toContain('DEMO-RES-004')
    expect(csv).not.toContain('DEMO-RES-005')
    await page.getByRole('combobox', { name: 'Filtrer par statut' }).selectOption('RUPTURE')
    await expect(page.getByRole('table')).toContainText('DEMO-RES-005')
    await expect(page.getByRole('table')).toContainText('Rupture')

    await page.getByRole('link', { name: 'Mouvements', exact: true }).click()
    await page.getByRole('combobox', { name: 'Type', exact: true }).selectOption('AJUSTEMENT')
    await expect(page.getByRole('row')).toHaveCount(16)
    await expect(page.locator('tbody tr').first()).toContainText('Ajustement')
    if (role === 'ADMIN') await page.screenshot({ path: path.join(local, 'screenshots', 'mouvements.png'), fullPage: true })

    const logoutResponse = page.waitForResponse(r => r.url().endsWith('/api/auth/logout'))
    await page.getByRole('button', { name: 'Se déconnecter' }).click()
    const logout = await logoutResponse
    expect(logout.status()).toBe(204)
    const setCookies = (await logout.headersArray()).filter(h => h.name.toLowerCase() === 'set-cookie').map(h => h.value)
    expect(setCookies.some(c => c.startsWith('STOCKPILOT_DEMO_SESSION='))).toBe(true)
    expect(setCookies.some(c => c.startsWith('JSESSIONID='))).toBe(false)
    await expect(page.getByRole('button', { name: 'Se connecter' })).toBeVisible()
  })
}
