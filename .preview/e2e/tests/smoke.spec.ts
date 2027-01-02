import { test, expect } from '@playwright/test';

// The app runs in mock mode with the two fixture lineups in tests/fixtures/ (see .preview/compose.yaml).
// These tests run after every deploy on data that persists (the /data volume), so they never change what "/"
// serves (no "Set as default") and only check what the fixtures guarantee.
const LINEUPS = [
  { id: '85142_OTA', channels: '6 channels', callSign: 'KAET', title: 'PBS NewsHour' },
  { id: '85142_AZ02490', channels: '4 channels', callSign: 'KTVK', title: 'Local News' },
];

test('health endpoint reports both lineups with their files written', async ({ request }) => {
  const res = await request.get('/health');
  expect(res.ok()).toBeTruthy();
  const body = await res.json();
  expect(body.status).toBe('healthy');
  expect(body.lineups).toEqual(LINEUPS.map((l) => l.id));
  expect(body.files_exist).toBe(true);
});

test('dashboard lists every lineup with its feed statistics', async ({ page }) => {
  await page.goto('/list');
  await expect(page.getByRole('heading', { name: 'Available XMLTV Lineups' })).toBeVisible();
  const main = page.getByRole('main');
  for (const lineup of LINEUPS) {
    const heading = main.getByRole('heading', { level: 2, name: `${lineup.id}.xml` });
    await expect(heading).toBeVisible();
    await expect(heading.getByRole('link')).toHaveAttribute('href', `/${lineup.id}.xml`);
    await expect(main).toContainText(lineup.channels);
  }
});

test('each lineup link serves its XMLTV feed', async ({ page, request }) => {
  await page.goto('/list');
  for (const lineup of LINEUPS) {
    const href = await page
      .getByRole('main')
      .getByRole('heading', { level: 2, name: `${lineup.id}.xml` })
      .getByRole('link')
      .getAttribute('href');
    expect(href).not.toBeNull();
    const res = await request.get(href!);
    expect(res.ok()).toBeTruthy();
    expect(res.headers()['content-type']).toContain('application/xml');
    const xml = await res.text();
    expect(xml).toContain('<tv ');
    expect(xml).toContain(`<display-name>${lineup.callSign}</display-name>`);
    expect(xml).toContain(lineup.title);
  }
});

test('state-changing endpoints reject GET requests', async ({ request }) => {
  const updateRes = await request.get('/update');
  expect(updateRes.status()).toBe(405);

  const defaultRes = await request.get('/set-default/85142_OTA');
  expect(defaultRes.status()).toBe(405);
});

test('Reload Feeds refreshes the feeds or reports cooldown', async ({ page, request }) => {
  await page.goto('/list');
  const [updateRes] = await Promise.all([
    page.waitForResponse(
      (res) => res.url().endsWith('/update') && res.request().method() === 'POST',
    ),
    page.getByRole('button', { name: /Reload Feeds/ }).click(),
  ]);

  if (updateRes.status() === 200) {
    await expect(page.getByText('Feeds refreshed successfully!')).toBeVisible();
    await expect(page).toHaveURL(/\/list\?refreshed=1/);
    const secondRes = await request.post('/update', { headers: { Accept: 'application/json' } });
    expect(secondRes.status()).toBe(429);
  } else {
    expect(updateRes.status()).toBe(429);
    await expect(page.getByText(/refresh was attempted recently/i)).toBeVisible();
    await expect(page).toHaveURL(/\/list\?cooldown=1/);
  }
  await expect(page.getByRole('main').getByRole('heading', { level: 2 })).toHaveCount(LINEUPS.length);
});
