import * as React from 'react';
import { Link as RouterLink, useLocation, useSearchParams } from 'react-router-dom';
import { KeyRound, MailCheck } from 'lucide-react';
import { AuthAlert, AuthField, AuthHeader, AuthPrimaryButton, AuthSplitLayout } from '../components/AuthPrimitives';
import { requestPasswordReset } from '../../../services/authApi';
import { normalizeEmail, suggestEmail, validateEmail } from '../validation';

const RESEND_SECONDS = 60;

type Sent = { email: string; message: string; devLink: string };

/** Caminho relativo do link de desenvolvimento (funciona mesmo se o Django usou outra origem). */
function toRelative(link?: string): string {
  if (!link) return '';
  try {
    const url = new URL(link, window.location.origin);
    return `${url.pathname}${url.search}`;
  } catch {
    return '';
  }
}

export default function ForgotPassword() {
  const location = useLocation();
  const [params] = useSearchParams();
  const initialEmail = (location.state as { email?: string } | null)?.email ?? params.get('email') ?? '';

  const [email, setEmail] = React.useState(initialEmail);
  const [touched, setTouched] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState('');
  const [errorCode, setErrorCode] = React.useState('');
  const [sent, setSent] = React.useState<Sent | null>(null);
  const [cooldown, setCooldown] = React.useState(0);

  React.useEffect(() => {
    if (cooldown <= 0) return undefined;
    const timer = window.setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  const emailError = validateEmail(email);
  const suggestion = !emailError ? suggestEmail(email) : null;

  const send = async (target: string) => {
    setSubmitting(true);
    setError('');
    setErrorCode('');
    const result = await requestPasswordReset(target);
    setSubmitting(false);
    if (!result.ok) {
      setError(result.fields?.email?.[0] ?? result.error);
      setErrorCode(result.code ?? '');
      if (result.code === 'throttled') setCooldown(RESEND_SECONDS);
      return false;
    }
    setSent({ email: target, message: result.message, devLink: toRelative(result.devLink) });
    setCooldown(RESEND_SECONDS);
    return true;
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTouched(true);
    if (emailError) {
      document.getElementById('email')?.focus();
      return;
    }
    await send(normalizeEmail(email));
  };

  if (sent) {
    return (
      <AuthSplitLayout>
        <div className="auth-sent">
          <span className="auth-sent-icon" aria-hidden="true">
            {sent.devLink ? <KeyRound size={24} /> : <MailCheck size={24} />}
          </span>
          <AuthHeader
            title={sent.devLink ? 'Link de redefinição gerado' : 'Confira seu e-mail'}
            subtitle={sent.message}
          />
        </div>

        {sent.devLink ? (
          <RouterLink to={sent.devLink} className="auth-btn-primary auth-btn-link">
            Criar nova senha agora
          </RouterLink>
        ) : (
          <>
            <div className="auth-sent-box">
              Enviamos o link para <strong>{sent.email}</strong>. Ele vale por 1 hora e só pode ser usado uma vez.
            </div>
            <ul className="auth-tips">
              <li>Não chegou? Procure na caixa de spam ou em “Promoções”.</li>
              <li>Confira se o endereço acima está certo.</li>
            </ul>
          </>
        )}

        {error ? <AuthAlert variant="error">{error}</AuthAlert> : null}

        <div className="auth-sent-actions">
          {!sent.devLink ? (
            <button
              type="button"
              className="auth-btn-secondary"
              disabled={cooldown > 0 || submitting}
              onClick={() => send(sent.email)}
            >
              {submitting ? <span className="auth-spinner auth-spinner--accent" aria-hidden="true" /> : null}
              {cooldown > 0 ? `Reenviar em ${cooldown}s` : 'Reenviar e-mail'}
            </button>
          ) : null}
          <button
            type="button"
            className="auth-link"
            onClick={() => {
              setSent(null);
              setError('');
            }}
          >
            Usar outro e-mail
          </button>
        </div>

        <p className="auth-switch-text">
          Lembrou a senha?{' '}
          <RouterLink to="/login" state={{ email: sent.email }} className="auth-link">
            Voltar ao login
          </RouterLink>
        </p>
      </AuthSplitLayout>
    );
  }

  return (
    <AuthSplitLayout>
      <AuthHeader
        title="Esqueceu sua senha?"
        subtitle="Informe o e-mail da sua conta e enviaremos um link para você criar uma nova senha."
      />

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
          autoFocus
          required
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (error) setError('');
          }}
          onBlur={() => setTouched(true)}
          error={touched && Boolean(emailError)}
          errorMessage={emailError}
          hint={
            suggestion ? (
              <>
                Você quis dizer{' '}
                <button type="button" className="auth-link auth-link--sm" onClick={() => setEmail(suggestion)}>
                  {suggestion}
                </button>
                ?
              </>
            ) : undefined
          }
        />

        {error ? (
          <AuthAlert variant="error">
            {error}
            {errorCode === 'email_not_found' ? (
              <>
                {' '}
                Confira se digitou certo ou{' '}
                <RouterLink to="/cadastro" className="auth-link">
                  crie uma conta
                </RouterLink>
                .
              </>
            ) : null}
          </AuthAlert>
        ) : null}

        <AuthPrimaryButton loading={submitting} disabled={cooldown > 0}>
          {submitting ? 'Enviando...' : cooldown > 0 ? `Aguarde ${cooldown}s` : 'Enviar link de redefinição'}
        </AuthPrimaryButton>
      </form>

      <p className="auth-switch-text">
        Lembrou a senha?{' '}
        <RouterLink to="/login" className="auth-link">
          Voltar ao login
        </RouterLink>
      </p>
    </AuthSplitLayout>
  );
}
