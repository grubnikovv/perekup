import { execFileSync } from "node:child_process";
import path from "node:path";
import { expect, type Page } from "@playwright/test";

const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
export const PASSWORD = "E2e-secret-123";

export function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
}

/** Waits for an email to `to` in Mailpit and returns the first link matching `path`. */
export async function linkFromEmail(to: string, path: string): Promise<string> {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) {
    const search = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}`);
    const { messages } = (await search.json()) as { messages: { ID: string }[] };
    for (const m of messages ?? []) {
      const msg = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as { Text: string };
      const match = msg.Text.match(new RegExp(`https?://[^\\s]+${path}\\?token=[\\w-]+`));
      if (match) return new URL(match[0]).pathname + new URL(match[0]).search;
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`No email with ${path} for ${to}`);
}

export async function registerAndVerify(page: Page, email: string, name = "Тест Тестов"): Promise<void> {
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Имя (необязательно)").fill(name);
  await page.getByLabel("Пароль").fill(PASSWORD);
  await page.getByRole("checkbox", { name: /пользовательское соглашение/ }).check();
  await page.getByRole("checkbox", { name: /обработку персональных данных/ }).check();
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.getByText("Проверьте почту")).toBeVisible();

  await page.goto(await linkFromEmail(email, "/verify-email"));
  await expect(page.getByText("Email подтверждён")).toBeVisible();
}

export async function login(page: Page, email: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill(PASSWORD);
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

/** Assign a plan through the admin CLI inside the api container (online payments arrive at stage 9). */
export function setPlan(email: string, code: string): void {
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.cli.set_plan", email, code], {
    cwd: path.resolve(__dirname, "../.."),
    stdio: "pipe",
  });
}

export function makeAdmin(email: string): void {
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.cli.make_admin", email], {
    cwd: path.resolve(__dirname, "../.."),
    stdio: "pipe",
  });
}
