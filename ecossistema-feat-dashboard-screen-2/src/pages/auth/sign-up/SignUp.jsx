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
  const [cpfError, setCpfError] = React.useState(false);
  const [cpfErrorMessage, setCpfErrorMessage] = React.useState("");
  const [cpfValue, setCpfValue] = React.useState("");

  const formatCpf = (value) => {
    const digits = String(value ?? "").replace(/\D/g, "").slice(0, 11);
    return digits
      .replace(/(\d{3})(\d)/, "$1.$2")
      .replace(/(\d{3})(\d)/, "$1.$2")
      .replace(/(\d{3})(\d{1,2})$/, "$1-$2");
  };

  const validateInputs = () => {
    const email = document.getElementById("email");
    const password = document.getElementById("password");
    const name = document.getElementById("name");
    const nicho = document.getElementById("nicho");
    const cpf = document.getElementById("cpf");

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

    const cpfDigits = String(cpf?.value ?? "").replace(/\D/g, "");
    const isValidCpfDigits = (digits) => {
      if (digits.length !== 11 || /^(\d)\1+$/.test(digits)) return false;
      let sum = 0;
      for (let i = 0; i < 9; i++) sum += parseInt(digits[i], 10) * (10 - i);
      let rev = 11 - (sum % 11);
      if (rev === 10 || rev === 11) rev = 0;
      if (rev !== parseInt(digits[9], 10)) return false;
      sum = 0;
      for (let i = 0; i < 10; i++) sum += parseInt(digits[i], 10) * (11 - i);
      rev = 11 - (sum % 11);
      if (rev === 10 || rev === 11) rev = 0;
      return rev === parseInt(digits[10], 10);
    };

    if (!isValidCpfDigits(cpfDigits)) {
      setCpfError(true);
      setCpfErrorMessage("Por favor, insira um CPF válido.");
      isValid = false;
    } else {
      setCpfError(false);
      setCpfErrorMessage("");
    }

    return isValid;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!validateInputs()) return;
    const data = new FormData(event.currentTarget);
    const emailValue = String(data.get("email") ?? "").trim().toLowerCase();
    const cpfDigits = String(data.get("cpf") ?? "").replace(/\D/g, "");
    setSubmitting(true);
    setSubmitError("");

    try {
      const receitaRes = await fetch(`https://brasilapi.com.br/api/cpf/v1/${cpfDigits}`);
      if (!receitaRes.ok) {
        setSubmitting(false);
        setCpfError(true);
        setCpfErrorMessage("Não foi possível validar o CPF na Receita Federal.");
        return;
      }
      const receitaData = await receitaRes.json();
      const birthStr = receitaData?.data_nascimento || receitaData?.nascimento;
      if (birthStr) {
        const birthDate = new Date(birthStr);
        const today = new Date();
        let age = today.getFullYear() - birthDate.getFullYear();
        const m = today.getMonth() - birthDate.getMonth();
        if (m < 0 || (m === 0 && today.getDate() < birthDate.getDate())) {
          age--;
        }
        if (Number.isNaN(age) || age < 18) {
          setSubmitting(false);
          setCpfError(true);
          setCpfErrorMessage("Cadastro permitido apenas para maiores de 18 anos.");
          return;
        }
      }
    } catch {
      setSubmitting(false);
      setCpfError(true);
      setCpfErrorMessage("Erro ao consultar CPF na API da Receita. Tente novamente.");
      return;
    }

    const result = await register(
      String(data.get("name") ?? ""),
      emailValue,
      String(data.get("password") ?? ""),
      {
        cpf: cpfDigits,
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

        <AuthField
          id="cpf"
          name="cpf"
          type="text"
          label="CPF"
          placeholder="000.000.000-00"
          value={cpfValue}
          onChange={(e) => setCpfValue(formatCpf(e.target.value))}
          maxLength={14}
          inputMode="numeric"
          required
          error={cpfError}
          errorMessage={cpfErrorMessage}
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
