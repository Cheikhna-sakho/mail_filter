import fs from "fs";
import path from "path";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { DEMO_NOW } from "./playwright.config";

/**
 * Screenshots of the screens that exist, for the portfolio.
 *
 * This is NOT a test: the file goes through the first run of the app (welcome screen →
 * import of the existing folders → mails by date → search → settings) and photographs each
 * step. It only runs through `npm run captures` (see playwright.config.ts next to it).
 *
 * Data: the demo database of backend/captures, rebuilt at each run. Every mail is
 * fictional and no mailbox is ever contacted; labels are created by the app itself when
 * the script validates the welcome screen.
 *
 * Output: `CAPTURES_DIR`, by default frontend/captures/out (ignored by git).
 */

const OUT = path.resolve(process.env.CAPTURES_DIR ?? path.join(__dirname, "out"));

const DESKTOP = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 };

const HIDE_NOISE = `
  nextjs-portal, [data-nextjs-toast], #__next-build-watcher { display: none !important; }
  *, *::before, *::after { caret-color: transparent !important; }
`;

/** Photographs the page once the network is quiet, without the Next dev overlay. */
const shot = async (page: Page, name: string) => {
  // Capped: the screens poll the API, a pending request must not eat the whole timeout.
  await page.waitForLoadState("networkidle", { timeout: 8_000 }).catch(() => undefined);
  await page.addStyleTag({ content: HIDE_NOISE });
  await page.mouse.move(0, 0);
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, `${name}.png`) });
};

/** What each existing folder of the demo mailboxes is, as the user would say it. */
const FOLDERS: [string, "contact" | "topic"][] = [
  ["Famille", "contact"],
  ["Logement", "topic"],
  ["Factures fournisseurs", "topic"],
  ["Clients/Moreau Architectes", "contact"],
  ["Clients/Garnier Immobilier", "contact"],
  ["Comptabilité", "topic"],
];

test.describe.serial("Portfolio screenshots: first run", () => {
  let context: BrowserContext;
  let page: Page;

  test.beforeAll(async ({ browser }) => {
    fs.mkdirSync(OUT, { recursive: true });
    context = await browser.newContext({ ...DESKTOP, locale: "fr-FR", timezoneId: "Europe/Paris" });
    page = await context.newPage();
    // Same "now" as the demo database: "Aujourd'hui" and "Hier" fall on the right mails.
    await page.clock.setFixedTime(new Date(DEMO_NOW));
  });

  test.afterAll(async () => {
    await context?.close();
  });

  test("01: welcome screen, opened by the first run", async () => {
    // No label yet and the welcome screen was never seen: the home page sends there.
    await page.goto("/");
    await expect(page).toHaveURL(/\/welcome$/, { timeout: 90_000 });
    await expect(page.getByText("Perso · 33 mails importés")).toBeVisible();
    await expect(page.getByLabel("Type du dossier Famille")).toBeVisible();
    await shot(page, "01-premiere-connexion");

    for (const [folder, type] of FOLDERS) {
      await page.getByLabel(`Type du dossier ${folder}`, { exact: true }).selectOption(type);
    }
    await page
      .getByRole("heading", { name: "2. Tes dossiers existants" })
      .evaluate((heading) => window.scrollTo(0, heading.getBoundingClientRect().top + window.scrollY - 64));
    await shot(page, "02-dossiers-et-labels");
  });

  test("02: import of the folders and default labels", async () => {
    await page.getByRole("button", { name: "Importer et commencer" }).click();
    await expect(page.getByRole("heading", { name: "C'est prêt" })).toBeVisible();
    await expect(page.getByText("Déjà importé").first()).toBeVisible();
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await shot(page, "03-import-termine");
  });

  test("03: mails by date, then a search", async () => {
    await page.getByRole("link", { name: "Voir mes mails" }).click();
    await expect(page.getByRole("heading", { name: "Mails par date" })).toBeVisible();
    await expect(page.getByText("Re: Planches du concours, version 3")).toBeVisible();
    await shot(page, "04-mails-par-date");

    await page.getByPlaceholder("Rechercher (objet, expéditeur, texte)…").fill("facture");
    await page.getByRole("button", { name: "Rechercher" }).click();
    await expect(page.getByText("Re: Planches du concours, version 3")).toBeHidden();
    await expect(page.getByText("Votre facture d'électricité de novembre")).toBeVisible();
    await shot(page, "05-recherche");
  });

  test("04: settings, authentication server to confirm", async () => {
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Boîtes connectées" })).toBeVisible();
    await expect(page.getByText("Détecté : mx.atelier-roux.example")).toBeVisible();
    // Confirmed for one mailbox, left to confirm for the other: both states on the image.
    await page.getByRole("button", { name: "Confirmer" }).first().click();
    await expect(page.getByText("mx.courriel.example · confirmé")).toBeVisible();
    await shot(page, "06-reglages");
  });
});
