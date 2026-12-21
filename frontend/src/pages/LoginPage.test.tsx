import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, it, expect, vi, beforeEach } from "vitest";
import LoginPage from "./LoginPage";

const mockLogin = vi.fn();
const mockRegister = vi.fn();

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    error: null,
    login: mockLogin,
    register: mockRegister,
    logout: vi.fn(),
    refreshMe: vi.fn(),
  }),
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mockLogin.mockReset();
    mockRegister.mockReset();
  });

  it("renders login form", () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByText("Вход")).toBeInTheDocument();
    expect(screen.getByLabelText(/Логин или email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Пароль/i)).toBeInTheDocument();
  });

  it("calls login on submit", async () => {
    mockLogin.mockResolvedValueOnce(undefined);
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    await user.type(screen.getByLabelText(/Логин или email/i), "testuser");
    await user.type(screen.getByLabelText(/Пароль/i), "password123");
    await user.click(screen.getByRole("button", { name: /Войти/i }));
    expect(mockLogin).toHaveBeenCalledWith("testuser", "password123");
  });
});


  it("switches to register mode and submits registration", async () => {
    mockRegister.mockResolvedValueOnce(undefined);
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: "Зарегистрироваться" }));
    expect(screen.getByRole("heading", { name: "Регистрация" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Email/i), "new@example.com");
    await user.type(screen.getByLabelText(/Отображаемое имя/i), "New User");
    await user.type(screen.getByRole('textbox', { name: /^Логин/i }), "newuser");
    await user.type(screen.getByLabelText(/^Пароль/i), "password123");
    await user.click(screen.getByRole("button", { name: "Зарегистрироваться" }));

    expect(mockRegister).toHaveBeenCalledWith("new@example.com", "newuser", "password123", "New User");
  });
