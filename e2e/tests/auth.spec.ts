import { expect, test } from "@playwright/test";
import { PASSWORD, linkFromEmail, login, registerAndVerify, uniqueEmail } from "./helpers";

test("регистрация → подтверждение email → вход → выход", async ({ page }) => {
  const email = uniqueEmail("signup");
  await registerAndVerify(page, email);
  await login(page, email);
  await expect(page.getByRole("heading", { name: /Здравствуйте, Тест Тестов/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Сводка" })).toBeVisible();

  // Logout lives in the sidebar on desktop and in the slide-over menu on mobile.
  const menu = page.getByTestId("mobile-menu");
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("button", { name: "Выйти" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login\?next=%2Fdashboard/);
});

test("вход без подтверждения email запрещён", async ({ page }) => {
  const email = uniqueEmail("unverified");
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill(PASSWORD);
  await page.getByRole("checkbox", { name: /пользовательское соглашение/ }).check();
  await page.getByRole("checkbox", { name: /обработку персональных данных/ }).check();
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.getByText("Проверьте почту")).toBeVisible();

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill(PASSWORD);
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page.getByText("Подтвердите email")).toBeVisible();
});

test("ошибки валидации и неверный пароль показываются по-русски", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(uniqueEmail("weak"));
  await page.getByLabel("Пароль").fill("123");
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await expect(page.getByText("Пароль должен быть не короче 8 символов")).toBeVisible();
  await expect(page.getByText(/нужно принять соглашение/)).toBeVisible();

  await page.goto("/login");
  await page.getByLabel("Email").fill(uniqueEmail("nobody"));
  await page.getByLabel("Пароль").fill("Wrong-pass-1");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page.getByText("Неверный email или пароль")).toBeVisible();
});

test("сброс пароля", async ({ page }) => {
  const email = uniqueEmail("reset");
  await registerAndVerify(page, email);
  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Отправить ссылку" }).click();
  await expect(page.getByText(/мы отправили на него ссылку/)).toBeVisible();

  await page.goto(await linkFromEmail(email, "/reset-password"));
  await page.getByLabel("Новый пароль").fill("Brand-new-pass-9");
  await page.getByRole("button", { name: "Сохранить пароль" }).click();
  await expect(page.getByText("Пароль изменён")).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Пароль").fill("Brand-new-pass-9");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
});
