import * as React from 'react';
import { useLocation, useNavigate, Link as RouterLink } from 'react-router-dom';
import {
  AuthAlert,
  AuthCheckbox,
  AuthField,
  AuthHeader,
  AuthPrimaryButton,
  PasswordField,
} from '../../components/AuthPrimitives';
import { login } from '../../../../services/authApi';
import { normalizeEmail, suggestEmail, validateEmail } from '../../validation';

type LocationState = {
  registered?: boolean;
  passwordReset?: boolean;
  sessionExpired?: boolean;
  email?: string;
  from?: { pathname?: string };
} | null;

export default function SignInCard() {
  const navigate = useNavigate();
  const location = useLocation();
  const locationState = location.state as LocationState;

  const [email, setEmail] = React.useState(locationState?.email ?? '');
  const [password, setPassword] = React.useState('');
  const [remember, setRemember] = React.useState(true);
  const [touched, setTouched] = React.useState({ email: false, password: false });
  const [submitting, setSubmitting] = React.useState(false);
  const [loginError, setLoginError] = React.useState('');

  const emailError = validateEmail(email);
  const passwordError = password ? '' : 'Informe sua senha.';
  const emailSuggestion = !emailError ? suggestEmail(email) : null;

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTouched({ email: true, password: true });
    if (emailError || passwordError) {
      document.getElementById(emailError ? 'email' : 'password')?.focus();
      return;
    }

    setSubmitting(true);
    setLoginError('');
    const result = await login(normalizeEmail(email), password, remember);
    setSubmitting(false);

    if (!result.ok) {
      setLoginError(
        result.code === 'invalid_credentials'
          ? 'E-mail ou senha incorretos. Confira os dados ou redefina sua senha.'
          : result.error,
      );
      return;
    }

    const fromPath = locationState?.from?.pathname;
    const target =
      fromPath && !['/', '/login', '/sign-up', '/cadastro', '/redefinir-senha'].includes(fromPath)
        ? fromPath
        : '/dashboardv2';
    navigate(target, { replace: true });
  };


  return (
    <>
      <AuthHeader
        title="Bem-vindo de volta"
        subtitle="Entre para gerenciar seus produtos, divulgações e métricas."
      />

      {locationState?.registered ? (
        <AuthAlert variant="success">
          Conta criada com sucesso! Entre com seu e-mail e senha para acessar o painel.
        </AuthAlert>
      ) : null}
      {locationState?.passwordReset ? (
        <AuthAlert variant="success">Senha redefinida! Entre com a sua nova senha.</AuthAlert>
      ) : null}
      {locationState?.sessionExpired ? (
        <AuthAlert variant="info">Sua sessão expirou. Entre novamente para continuar.</AuthAlert>
      ) : null}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <AuthField
          id="email"
          name="email"
          type="email"
          inputMode="email"
          label="E-mail"
          placeholder="nome@email.com"
          autoComplete="email"
          autoCapitalize="none"
          spellCheck={false}
          autoFocus={!locationState?.email}
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          onBlur={() => setTouched((t) => ({ ...t, email: true }))}
          error={touched.email && Boolean(emailError)}
          errorMessage={emailError}
          hint={
            emailSuggestion ? (
              <>
                Você quis dizer{' '}
                <button type="button" className="auth-link auth-link--sm" onClick={() => setEmail(emailSuggestion)}>
                  {emailSuggestion}
                </button>
                ?
              </>
            ) : undefined
          }
        />

        <PasswordField
          id="password"
          name="password"
          label="Senha"
          placeholder="Sua senha"
          autoComplete="current-password"
          autoFocus={Boolean(locationState?.email)}
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          onBlur={() => setTouched((t) => ({ ...t, password: true }))}
          error={touched.password && Boolean(passwordError)}
          errorMessage={passwordError}
        />

        <div className="auth-row-between">
          <AuthCheckbox
            id="remember"
            name="remember"
            label="Lembrar de mim"
            checked={remember}
            onChange={(e) => setRemember(e.target.checked)}
          />
          <RouterLink
            to="/esqueci-senha"
            state={{ email: emailError ? '' : normalizeEmail(email) }}
            className="auth-link"
          >
            Esqueceu sua senha?
          </RouterLink>
        </div>

        {loginError ? <AuthAlert variant="error">{loginError}</AuthAlert> : null}

        <AuthPrimaryButton loading={submitting}>
          {submitting ? 'Entrando...' : 'Entrar no painel'}
        </AuthPrimaryButton>
      </form>

      <p className="auth-switch-text">
        Não tem conta?{' '}
        <RouterLink to="/sign-up" className="auth-link">
          Cadastre-se grátis
        </RouterLink>
      </p>
    </>
  );
}
