import { chromium } from 'playwright';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

const appUrl = process.env.FRIDGEMATE_WEB_URL ?? 'http://127.0.0.1:5173/';
const outputDir = resolve(process.cwd(), '../docs/screenshots');

async function seedDashboard(page) {
  await page.goto(appUrl, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: 'Run capture' }).click();
  await page.getByRole('heading', { name: 'apples' }).waitFor({ timeout: 15000 });
  await page.getByRole('button', { name: 'Run capture' }).waitFor({ timeout: 15000 });
}

async function capture(viewport, fileName) {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport });
  const consoleMessages = [];
  page.on('console', (message) => {
    const text = message.text();
    if (['error', 'warning'].includes(message.type()) && !text.includes('Failed to load resource')) {
      consoleMessages.push(`${message.type()}: ${text}`);
    }
  });

  await seedDashboard(page);
  await page.screenshot({
    path: resolve(outputDir, fileName),
    fullPage: true,
  });
  await browser.close();

  if (consoleMessages.length) {
    throw new Error(`Console issues while capturing ${fileName}:\n${consoleMessages.join('\n')}`);
  }
}

await mkdir(outputDir, { recursive: true });
await capture({ width: 1440, height: 1000 }, 'fridgemate-dashboard-desktop.png');
await capture({ width: 390, height: 900 }, 'fridgemate-dashboard-mobile.png');
console.log(`Screenshots written to ${outputDir}`);
