import { expect, test } from "@playwright/test";
import { linkFromEmail, login, makeAdmin, registerAndVerify, setPlan, uniqueEmail } from "./helpers";

test("переключение темы сохраняется в профиле", async ({ page }) => {
  const email = uniqueEmail("theme");
  await registerAndVerify(page, email);
  await login(page, email);
  const html = page.locator("html");
  const toggle = page.getByRole("switch", { name: "Тёмная тема" }).filter({ visible: true });
  if ((await toggle.getAttribute("aria-checked")) === "true") await toggle.click(); // start from light
  await expect(html).not.toHaveClass(/dark/);
  await toggle.click(); // tap anywhere on the pill
  await expect(html).toHaveClass(/dark/);
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await expect(html).toHaveClass(/dark/);
});

test("разделы будущих этапов честно помечены", async ({ page }) => {
  const email = uniqueEmail("stages");
  await registerAndVerify(page, email);
  await login(page, email);
  await page.goto("/search");
  await expect(page.getByText("Раздел появится на этапе 2")).toBeVisible();
  await page.goto("/cost-profiles");
  await expect(page.getByText("Раздел появится на этапе 3")).toBeVisible();
});

test("команда: создание и приглашение коллеги", async ({ page, browser }) => {
  const owner = uniqueEmail("owner");
  const colleague = uniqueEmail("colleague");
  await registerAndVerify(page, owner);
  await login(page, owner);
  // On the free plan teams are locked.
  await page.goto("/team");
  await expect(page.getByText("Команды — на тарифе «Бизнес»")).toBeVisible();
  setPlan(owner, "BUSINESS");
  await page.reload();
  await page.getByLabel("Название новой команды").fill("Автоподбор Север");
  await page.getByRole("button", { name: "Создать команду" }).click();
  await expect(page.getByRole("heading", { name: "Автоподбор Север" })).toBeVisible();
  await page.getByLabel("Пригласить по email").fill(colleague);
  await page.getByRole("button", { name: "Пригласить" }).click();
  await expect(page.getByText("Ожидают принятия")).toBeVisible();

  const context = await browser.newContext();
  const other = await context.newPage();
  await registerAndVerify(other, colleague, "Коллега");
  const inviteLink = await linkFromEmail(colleague, "/invites/accept");
  await other.goto(inviteLink);
  await other.getByRole("link", { name: "Войти" }).click();
  await other.getByLabel("Email").fill(colleague);
  await other.getByLabel("Пароль").fill("E2e-secret-123");
  await other.getByRole("button", { name: "Войти" }).click();
  await expect(other.getByText("Вы присоединились к команде «Автоподбор Север»")).toBeVisible();
  await context.close();

  await page.reload();
  await expect(page.getByText("Коллега")).toBeVisible();
  await expect(page.getByText("2 из 5 мест")).toBeVisible();
});

test("нет горизонтальной прокрутки на страницах", async ({ page }) => {
  for (const path of ["/", "/login", "/register"]) {
    await page.goto(path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  const email = uniqueEmail("layout");
  await registerAndVerify(page, email);
  await login(page, email);
  for (const path of ["/dashboard", "/settings", "/team"]) {
    await page.goto(path);
    await expect(page.locator("main")).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
});

test("тарифы: бесплатный по умолчанию, сравнение тарифов", async ({ page }) => {
  const email = uniqueEmail("plans");
  await registerAndVerify(page, email);
  await login(page, email);
  await page.goto("/plans");
  for (const name of ["Бесплатный", "Старт", "Про", "Бизнес"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
  await expect(page.getByText("ваш тариф")).toBeVisible();
});

test("владелец выдаёт тариф по ID на срок", async ({ page, browser }) => {
  const relative = uniqueEmail("relative");
  const ctx = await browser.newContext();
  const rp = await ctx.newPage();
  await registerAndVerify(rp, relative, "Родственник");
  await login(rp, relative);
  await rp.goto("/settings");
  const idText = await rp.getByTitle("Скопировать ID").innerText();
  const publicId = idText.match(/\d{7}/)![0];

  const owner = uniqueEmail("admin");
  await registerAndVerify(page, owner);
  makeAdmin(owner);
  await login(page, owner);
  await page.goto("/admin");
  await page.getByLabel("ID или email").fill(publicId);
  await page.getByRole("button", { name: "Найти" }).click();
  await expect(page.getByText(`ID ${publicId}`)).toBeVisible();
  await page.getByLabel("Тариф").selectOption("PRO");
  await page.getByLabel("Срок").selectOption("30");
  await page.getByRole("button", { name: "Выдать тариф" }).click();
  await expect(page.getByText(/^до \d{2}\.\d{2}\.\d{4}$/)).toBeVisible();

  await rp.goto("/settings");
  await expect(rp.getByText("Про", { exact: true })).toBeVisible();
  await ctx.close();
});
