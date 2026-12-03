import * as React from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import {
  AuthAlert,
  AuthCheckbox,
  AuthField,
  AuthHeader,
  AuthPrimaryButton,
  AuthSplitLayout,
} from "../components/AuthPrimitives";
import { register } from "@/services/authApi";

export default function SignUp() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState("");
  const [nameError, setNameError] = React.useState(false);
  const [nameErrorMessage, setNameErrorMessage] = React.useState("");
  const [emailError, setEmailError] = React.useState(false);
  const [emailErrorMessage, setEmailErrorMessage] = React.useState("");
  const [passwordError, setPasswordError] = React.useState(false);
  const [passwordErrorMessage, setPasswordErrorMessage] = React.useState("");
  const [nichoError, setNichoError] = React.useState(false);
  const [nichoErrorMessage, setNichoErrorMessage] = React.useState("");

  const validateInputs = () => {
    const email = document.getElementById("email");
    const password = document.getElementById("password");
    const name = document.getElementById("name");
    const nicho = document.getElementById("nicho");

    let isValid = true;

    if (!email?.value || !/\S+@\S+\.\S+/.test(email.value)) {
      setEmailError(true);
      setEmailErrorMessage("Por favor, insira um e-mail válido.");
      isValid = false;
    } else {
      setEmailError(false);
      setEmailErrorMessage("");
    }

    if (!password?.value || password.value.length < 6) {
      setPasswordError(true);
      setPasswordErrorMessage("A senha deve ter pelo menos 6 caracteres.");
      isValid = false;
    } else {
      setPasswordError(false);
      setPasswordErrorMessage("");
    }

    if (!name?.value || name.value.trim().length < 1) {
      setNameError(true);
      setNameErrorMessage("O nome é obrigatório.");
      isValid = false;
    } else {
      setNameError(false);
      setNameErrorMessage("");
    }

    if (!nicho?.value || nicho.value.trim().length < 2) {
      setNichoError(true);
      setNichoErrorMessage("Informe seu nicho de atuação.");
      isValid = false;
    } else {
      setNichoError(false);
      setNichoErrorMessage("");
    }

    return isValid;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!validateInputs()) return;
    const data = new FormData(event.currentTarget);
    const emailValue = String(data.get("email") ?? "").trim().toLowerCase();
    setSubmitting(true);
    setSubmitError("");

    const result = await register(
      String(data.get("name") ?? ""),
      emailValue,
      String(data.get("password") ?? ""),
      {
        telefone: String(data.get("telefone") ?? ""),
        nicho: String(data.get("nicho") ?? ""),
      }
    );
    setSubmitting(false);
    if (!result.ok) {
      setSubmitError(result.error);
      return;
    }
    navigate("/login", {
      replace: true,
      state: { registered: true, email: emailValue },
    });
  };

  return (
    <AuthSplitLayout>
      <AuthHeader
        title="Criar conta"
        subtitle="Preencha seus dados para configurar seu perfil no Scallora."
      />

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <AuthField
          id="name"
          name="name"
          type="text"
          label="Nome completo"
          placeholder="Seu nome"
          autoComplete="name"
          required
          error={nameError}
          errorMessage={nameErrorMessage}
        />

        <AuthField
          id="email"
          name="email"
          type="email"
          label="E-mail"
          placeholder="seu@email.com"
          autoComplete="email"
          required
          error={emailError}
          errorMessage={emailErrorMessage}
        />

        <div className="auth-grid-2">
          <AuthField
            id="nicho"
            name="nicho"
            type="text"
            label="Nicho de atuação"
            placeholder="Ex: Casa, Tech, Moda"
            required
            error={nichoError}
            errorMessage={nichoErrorMessage}
          />

          <AuthField
            id="telefone"
            name="telefone"
            type="tel"
            label="Telefone (opcional)"
            placeholder="(11) 99999-9999"
            autoComplete="tel"
          />
        </div>

        <AuthField
          id="password"
          name="password"
          type="password"
          label="Senha"
          placeholder="••••••"
          autoComplete="new-password"
          required
          error={passwordError}
          errorMessage={passwordErrorMessage}
        />

        <AuthCheckbox
          id="allowExtraEmails"
          name="allowExtraEmails"
          value="allowExtraEmails"
          label="Quero receber atualizações e novidades por e-mail."
        />

        {submitError ? <AuthAlert variant="error">{submitError}</AuthAlert> : null}

        <AuthPrimaryButton disabled={submitting}>
          {submitting ? "Cadastrando..." : "Criar minha conta"}
        </AuthPrimaryButton>
      </form>

      <p className="auth-switch-text">
        Já tem uma conta?{" "}
        <RouterLink to="/login" className="auth-link">
          Entrar
        </RouterLink>
      </p>
    </AuthSplitLayout>
  );
}
