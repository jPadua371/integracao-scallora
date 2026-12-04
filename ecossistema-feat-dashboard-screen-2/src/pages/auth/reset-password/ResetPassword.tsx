import * as React from 'react';
import { Link as RouterLink, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AuthAlert,
  AuthHeader,
  AuthPrimaryButton,
  AuthSplitLayout,
  PasswordChecklist,
  PasswordField,
} from '../components/AuthPrimitives';
import { confirmPasswordReset, validatePasswordResetLink } from '../../../services/authApi';
import { validateNewPassword } from '../validation';

type LinkState = 'checking' | 'valid' | 'invalid';

export default function ResetPassword() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const uid = params.get('uid') ?? '';
  const token = params.get('token') ?? '';

  const [linkState, setLinkState] = React.useState<LinkState>('checking');
  const [linkError, setLinkError] = React.useState('');
  const [password, setPassword] = React.useState('');
  const [confirm, setConfirm] = React.useState('');
  const [touched, setTouched] = React.useState({ password: false, confirm: false });
  const [serverError, setServerError] = React.useState('');
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    if (!uid || !token) {
      setLinkState('invalid');
      setLinkError('Link de redefinição incompleto. Abra o link exatamente como chegou no e-mail.');
      return;
    }
    validatePasswordResetLink(uid, token).then((res) => {
      if (cancelled) return;
      if (res.ok) {
        setLinkState('valid');
      } else {
        setLinkState('invalid');
        setLinkError(res.error);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [uid, token]);

  const passwordError = validateNewPassword(password);
  const confirmError = !confirm ? 'Repita a nova senha.' : confirm !== password ? 'As senhas não coincidem.' : '';

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTouched({ password: true, confirm: true });
    if (passwordError || confirmError) {
      document.getElementById(passwordError ? 'new-password' : 'confirm-password')?.focus();
      return;
    }
    setSubmitting(true);
    setServerError('');
    const res = await confirmPasswordReset(uid, token, password, confirm);
    setSubmitting(false);
    if (!res.ok) {
      if (res.code === 'invalid_token') {
        setLinkState('invalid');
        setLinkError(res.error);
        return;
      }
      setServerError(res.fields?.password?.[0] ?? res.fields?.password_confirm?.[0] ?? res.error);
      return;
    }
    navigate('/login', { replace: true, state: { passwordReset: true } });
  };

  return (
    <AuthSplitLayout>
      <AuthHeader title="Criar nova senha" subtitle="Escolha uma senha forte que você ainda não usou no Scallora." />

      {linkState === 'checking' ? (
        <div className="auth-loading" role="status">
          <span className="auth-spinner auth-spinner--accent" aria-hidden="true" />
          Validando o link...
        </div>
      ) : null}

      {linkState === 'invalid' ? (
        <>
          <AuthAlert variant="error">{linkError}</AuthAlert>
          <p className="auth-switch-text">
            <RouterLink to="/esqueci-senha" className="auth-link">
              Pedir um novo link
            </RouterLink>{' '}
            ou{' '}
            <RouterLink to="/login" className="auth-link">
              voltar ao login
            </RouterLink>
            .
          </p>
        </>
      ) : null}

      {linkState === 'valid' ? (
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <div className="auth-field-group">
            <PasswordField
              id="new-password"
              name="password"
              label="Nova senha"
              placeholder="Crie uma senha forte"
              autoComplete="new-password"
              autoFocus
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, password: true }))}
              error={touched.password && Boolean(passwordError)}
            />
            <PasswordChecklist password={password} showInvalid={touched.password} />
          </div>

          <PasswordField
            id="confirm-password"
            name="password_confirm"
            label="Confirmar nova senha"
            placeholder="Repita a senha"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            onBlur={() => setTouched((t) => ({ ...t, confirm: true }))}
            error={touched.confirm && Boolean(confirmError)}
            errorMessage={confirmError}
          />

          {serverError ? <AuthAlert variant="error">{serverError}</AuthAlert> : null}

          <AuthPrimaryButton loading={submitting}>
            {submitting ? 'Salvando...' : 'Salvar nova senha'}
          </AuthPrimaryButton>

          <p className="auth-switch-text">
            Lembrou a senha?{' '}
            <RouterLink to="/login" className="auth-link">
              Voltar ao login
            </RouterLink>
          </p>
        </form>
      ) : null}
    </AuthSplitLayout>
  );
}
