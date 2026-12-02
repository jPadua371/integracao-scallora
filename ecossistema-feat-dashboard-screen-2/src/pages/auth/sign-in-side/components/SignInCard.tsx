import * as React from 'react';
import { useLocation, useNavigate, Link as RouterLink } from 'react-router-dom';
import {
  AuthAlert,
  AuthCheckbox,
  AuthDivider,
  AuthField,
  AuthGoogleButton,
  AuthHeader,
  AuthPrimaryButton,
} from '../../components/AuthPrimitives';
import ForgotPassword from './ForgotPassword';
import { login } from '../../../../services/authApi';

export default function SignInCard() {
  const navigate = useNavigate();
  const location = useLocation();
  const locationState = location.state as {
    registered?: boolean;
    email?: string;
    from?: { pathname?: string };
  } | null;

  const [emailError, setEmailError] = React.useState(false);
  const [emailErrorMessage, setEmailErrorMessage] = React.useState('');
  const [passwordError, setPasswordError] = React.useState(false);
  const [passwordErrorMessage, setPasswordErrorMessage] = React.useState('');
  const [open, setOpen] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [loginError, setLoginError] = React.useState('');

  const handleClickOpen = () => {
    setOpen(true);
  };

  const handleClose = () => {
    setOpen(false);
  };

  const validateInputs = () => {
    const email = document.getElementById('email') as HTMLInputElement | null;
    const password = document.getElementById('password') as HTMLInputElement | null;

    let isValid = true;

    if (!email?.value || !/\S+@\S+\.\S+/.test(email.value)) {
      setEmailError(true);
      setEmailErrorMessage('Informe um e-mail válido.');
      isValid = false;
    } else {
      setEmailError(false);
      setEmailErrorMessage('');
    }

    if (!password?.value || password.value.length < 6) {
      setPasswordError(true);
      setPasswordErrorMessage('A senha deve ter pelo menos 6 caracteres.');
      isValid = false;
    } else {
      setPasswordError(false);
      setPasswordErrorMessage('');
    }

    return isValid;
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!validateInputs()) {
      return;
    }

    const data = new FormData(event.currentTarget);
    setSubmitting(true);
    setLoginError('');
    const result = await login(
      String(data.get('email') ?? ''),
      String(data.get('password') ?? ''),
    );
    setSubmitting(false);

    if (!result.ok) {
      setLoginError(result.error);
      return;
    }

    const target =
      locationState?.from?.pathname && locationState.from.pathname !== '/'
        ? locationState.from.pathname
        : '/dashboardv2';
    navigate(target, { replace: true });
  };

  return (
    <>
      <AuthHeader
        title="Entrar"
        subtitle="Acesse sua conta para gerenciar coletas, catálogo e métricas."
      />

      {locationState?.registered ? (
        <AuthAlert variant="success">
          Conta criada com sucesso! Faça login para acessar seu dashboard.
        </AuthAlert>
      ) : null}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <AuthField
          key={locationState?.email ?? 'empty'}
          defaultValue={locationState?.email ?? ''}
          id="email"
          name="email"
          type="email"
          label="E-mail"
          placeholder="suaconta@email.com"
          autoComplete="email"
          autoFocus={!locationState?.email}
          required
          error={emailError}
          errorMessage={emailErrorMessage}
        />

        <AuthField
          id="password"
          name="password"
          type="password"
          label="Senha"
          placeholder="••••••"
          autoComplete="current-password"
          autoFocus={Boolean(locationState?.email)}
          required
          error={passwordError}
          errorMessage={passwordErrorMessage}
        />

        <div className="auth-row-between">
          <AuthCheckbox id="remember" name="remember" value="remember" label="Lembrar de mim" />
          <button type="button" onClick={handleClickOpen} className="auth-link">
            Esqueceu sua senha?
          </button>
        </div>

        {loginError ? <AuthAlert variant="error">{loginError}</AuthAlert> : null}

        <AuthPrimaryButton disabled={submitting}>
          {submitting ? 'Entrando...' : 'Entrar no painel'}
        </AuthPrimaryButton>
      </form>

      <AuthDivider label="ou" />

      <AuthGoogleButton
        onClick={() =>
          setLoginError(
            'Login com Google será habilitado em breve. Use seu e-mail e senha.',
          )
        }
      >
        Entrar com Google
      </AuthGoogleButton>

      <p className="auth-switch-text">
        Não tem conta?{' '}
        <RouterLink to="/sign-up" className="auth-link">
          Cadastre-se
        </RouterLink>
      </p>

      <ForgotPassword open={open} handleClose={handleClose} />
    </>
  );
}
