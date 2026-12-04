import * as React from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import {
  AuthAlert,
  AuthCheckbox,
  AuthField,
  AuthHeader,
  AuthPrimaryButton,
  AuthSplitLayout,
  PasswordChecklist,
  PasswordField,
} from "../components/AuthPrimitives";
import { checkEmailAvailability, register } from "@/services/authApi";
import { normalizeEmail, suggestEmail, validateEmail, validateNewPassword } from "../validation";

const FIELD_ORDER = ["name", "email", "nicho", "telefone", "password"];
// Nomes de campo do Django -> nomes de campo do formulário
const SERVER_FIELD_MAP = { nome: "name", email: "email", nicho: "nicho", telefone: "telefone", password: "password", password_confirm: "password" };

function validateField(name, values) {
  switch (name) {
    case "name":
      return values.name.trim().length >= 2 ? "" : "Informe seu nome.";
    case "email":
      return validateEmail(values.email);
    case "nicho":
      return values.nicho.trim().length >= 2 ? "" : "Informe seu nicho de atuação.";
    case "telefone": {
      const digits = values.telefone.replace(/\D/g, "");
      return !digits || (digits.length >= 10 && digits.length <= 13) ? "" : "Informe um telefone com DDD.";
    }
    case "password":
      return validateNewPassword(values.password);
    default:
      return "";
  }
}

/** Máscara simples para telefone brasileiro: (11) 99999-9999 */
function formatPhone(value) {
  const d = value.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 2) return d ? `(${d}` : "";
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

export default function SignUp() {
  const navigate = useNavigate();
  const [values, setValues] = React.useState({ name: "", email: "", nicho: "", telefone: "", password: "" });
  const [touched, setTouched] = React.useState({});
  const [serverErrors, setServerErrors] = React.useState({});
  const [submitting, setSubmitting] = React.useState(false);
  const [submitError, setSubmitError] = React.useState("");
  // Resultado da checagem no servidor (domínio existe? e-mail já cadastrado?), por e-mail.
  const [emailCheck, setEmailCheck] = React.useState({ email: "", status: "idle", error: "" });
  const emailCheckSeq = React.useRef(0);

  const currentEmail = normalizeEmail(values.email);
  const remoteEmail = emailCheck.email === currentEmail ? emailCheck : { status: "idle", error: "" };

  const errorFor = (name) =>
    serverErrors[name] ||
    validateField(name, values) ||
    (name === "email" && remoteEmail.status === "invalid" ? remoteEmail.error : "");
  const showError = (name) => Boolean(touched[name] && errorFor(name));
  const emailSuggestion = !validateEmail(values.email) ? suggestEmail(values.email) : null;

  const setField = (name, value) => {
    setValues((v) => ({ ...v, [name]: value }));
    if (serverErrors[name]) setServerErrors((e) => ({ ...e, [name]: "" }));
  };

  const runEmailCheck = React.useCallback(async (rawEmail) => {
    const email = normalizeEmail(rawEmail);
    if (validateEmail(email)) return null;
    const seq = ++emailCheckSeq.current;
    setEmailCheck({ email, status: "checking", error: "" });
    const result = await checkEmailAvailability(email);
    if (seq !== emailCheckSeq.current) return null;
    const next =
      result.status === "invalid"
        ? { email, status: "invalid", error: result.error }
        : { email, status: result.status === "ok" ? "ok" : "idle", error: "" };
    setEmailCheck(next);
    return next;
  }, []);

  const fieldProps = (name) => ({
    id: name,
    name,
    value: values[name],
    onChange: (e) => setField(name, name === "telefone" ? formatPhone(e.target.value) : e.target.value),
    onBlur: () => {
      setTouched((t) => ({ ...t, [name]: true }));
      if (name === "email" && remoteEmail.status === "idle") runEmailCheck(values.email);
    },
    error: showError(name),
    errorMessage: errorFor(name),
  });

  const handleSubmit = async (event) => {
    event.preventDefault();
    const allTouched = Object.fromEntries(FIELD_ORDER.map((f) => [f, true]));
    setTouched(allTouched);
    const firstInvalid = FIELD_ORDER.find((f) => validateField(f, values));
    if (firstInvalid) {
      document.getElementById(firstInvalid)?.focus();
      return;
    }
    // Garante a checagem do e-mail mesmo se o usuário não saiu do campo.
    const check = remoteEmail.status === "idle" || remoteEmail.status === "checking"
      ? await runEmailCheck(values.email)
      : remoteEmail;
    if (check?.status === "invalid") {
      document.getElementById("email")?.focus();
      return;
    }

    const emailValue = normalizeEmail(values.email);
    setSubmitting(true);
    setSubmitError("");
    setServerErrors({});

    const result = await register(values.name, emailValue, values.password, {
      telefone: values.telefone,
      nicho: values.nicho,
    });
    setSubmitting(false);

    if (!result.ok) {
      const mapped = {};
      for (const [serverName, messages] of Object.entries(result.fields ?? {})) {
        const local = SERVER_FIELD_MAP[serverName];
        if (local && messages?.length && !mapped[local]) mapped[local] = messages[0];
      }
      if (Object.keys(mapped).length) {
        setServerErrors(mapped);
        const first = FIELD_ORDER.find((f) => mapped[f]);
        if (first) document.getElementById(first)?.focus();
      } else {
        setSubmitError(result.error);
      }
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
        subtitle="Leva menos de um minuto. Preencha seus dados para começar no Scallora."
      />

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <AuthField
          {...fieldProps("name")}
          type="text"
          label="Nome completo"
          placeholder="Seu nome"
          autoComplete="name"
          autoFocus
          required
        />

        <AuthField
          {...fieldProps("email")}
          type="email"
          inputMode="email"
          label="E-mail"
          placeholder="nome@email.com"
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          required
          hint={
            remoteEmail.status === "checking" ? (
              <span className="auth-field-status">
                <span className="auth-spinner auth-spinner--accent auth-spinner--sm" aria-hidden="true" />
                Verificando e-mail...
              </span>
            ) : emailSuggestion ? (
              <>
                Você quis dizer{" "}
                <button type="button" className="auth-link auth-link--sm" onClick={() => {
                    setField("email", emailSuggestion);
                    runEmailCheck(emailSuggestion);
                  }}>
                  {emailSuggestion}
                </button>
                ?
              </>
            ) : remoteEmail.status === "ok" ? (
              <span className="auth-field-status auth-field-status--ok">E-mail disponível</span>
            ) : undefined
          }
        />

        <div className="auth-grid-2">
          <AuthField
            {...fieldProps("nicho")}
            type="text"
            label="Nicho de atuação"
            placeholder="Ex: Casa, Tech, Moda"
            required
          />

          <AuthField
            {...fieldProps("telefone")}
            type="tel"
            inputMode="tel"
            label="Telefone (opcional)"
            placeholder="(11) 99999-9999"
            autoComplete="tel"
          />
        </div>

        <div className="auth-field-group">
          <PasswordField
            {...fieldProps("password")}
            // Regras locais aparecem no checklist; texto só para erros do servidor
            // (ex.: senha muito comum ou parecida com o e-mail).
            errorMessage={serverErrors.password}
            label="Senha"
            placeholder="Crie uma senha forte"
            autoComplete="new-password"
            required
          />
          <PasswordChecklist password={values.password} showInvalid={Boolean(touched.password)} />
        </div>

        <AuthCheckbox
          id="allowExtraEmails"
          name="allowExtraEmails"
          value="allowExtraEmails"
          label="Quero receber atualizações e novidades por e-mail."
        />

        {submitError ? <AuthAlert variant="error">{submitError}</AuthAlert> : null}

        <AuthPrimaryButton loading={submitting}>
          {submitting ? "Criando sua conta..." : "Criar minha conta"}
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
