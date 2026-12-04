import * as React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Check, Eye, EyeOff } from 'lucide-react';
import scalloraLogo from '../../../assets/imagens/LogoScallora.png';
import { AnimatedThemeToggler } from '../../../components/ui/animated-theme-toggler';
import { PASSWORD_RULES } from '../validation';
import '../auth.css';

export function ScalloraLogo() {
  return (
    <Link to="/" className="auth-logo" aria-label="Scallora — página inicial">
      <img src={scalloraLogo} alt="" className="auth-logo-img" />
      <span className="auth-logo-text">SCALLORA</span>
    </Link>
  );
}

export function GoogleIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M15.68 8.18182C15.68 7.61455 15.6291 7.06909 15.5345 6.54545H8V9.64364H12.3055C12.1164 10.64 11.5491 11.4836 10.6982 12.0509V14.0655H13.2945C14.8073 12.6691 15.68 10.6182 15.68 8.18182Z"
        fill="#4285F4"
      />
      <path
        d="M8 16C10.16 16 11.9709 15.2873 13.2945 14.0655L10.6982 12.0509C9.98545 12.5309 9.07636 12.8218 8 12.8218C5.92 12.8218 4.15273 11.4182 3.52 9.52727H0.858182V11.5927C2.17455 14.2036 4.87273 16 8 16Z"
        fill="#34A853"
      />
      <path
        d="M3.52 9.52C3.36 9.04 3.26545 8.53091 3.26545 8C3.26545 7.46909 3.36 6.96 3.52 6.48V4.41455H0.858182C0.312727 5.49091 0 6.70545 0 8C0 9.29455 0.312727 10.5091 0.858182 11.5855L2.93091 9.97091L3.52 9.52Z"
        fill="#FBBC05"
      />
      <path
        d="M8 3.18545C9.17818 3.18545 10.2255 3.59273 11.0618 4.37818L13.3527 2.08727C11.9636 0.792727 10.16 0 8 0C4.87273 0 2.17455 1.79636 0.858182 4.41455L3.52 6.48C4.15273 4.58909 5.92 3.18545 8 3.18545Z"
        fill="#EA4335"
      />
    </svg>
  );
}

const DEFAULT_BENEFITS = [
  'Multi-marketplaces',
  'Melhores produtos',
  'Métricas simplificadas',
  'Vendas seguras',
];

interface AuthSplitLayoutProps {
  children: React.ReactNode;
  benefits?: string[];
}

export function AuthSplitLayout({ children, benefits = DEFAULT_BENEFITS }: AuthSplitLayoutProps) {
  return (
    <div className="auth-root">
      <div className="auth-shell">
        <aside className="auth-brand-col" aria-label="Sobre o Scallora">
          <div className="auth-brand-grid" aria-hidden="true" />
          <div className="auth-brand-glow" aria-hidden="true" />

          <div className="auth-brand-top">
            <Link to="/" className="auth-logo auth-logo--light" aria-label="Scallora — página inicial">
              <img src={scalloraLogo} alt="" className="auth-logo-img" />
              <span className="auth-logo-text">SCALLORA</span>
            </Link>
          </div>

          <div className="auth-brand-body">
            <span className="auth-brand-eyebrow">Plataforma completa para afiliados</span>
            <h2 className="auth-brand-quote">
              Tudo que um afiliado precisa{' '}
              <span className="auth-brand-quote-accent">no mesmo ambiente</span>
            </h2>
            <ul className="auth-brand-list">
              {benefits.map((item) => (
                <li key={item} className="auth-brand-item">
                  <span className="auth-brand-marker" aria-hidden="true">
                    <Check size={14} strokeWidth={3} />
                  </span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <span className="auth-brand-footer">© {new Date().getFullYear()} Scallora</span>
        </aside>

        <main className="auth-form-col">
          <div className="auth-topbar">
            <Link to="/" className="auth-back-link">
              <ArrowLeft size={16} />
              <span>Voltar ao início</span>
            </Link>
            <AnimatedThemeToggler />
          </div>

          <div className="auth-form-container">
            <div className="auth-mobile-logo">
              <ScalloraLogo />
            </div>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}

interface AuthHeaderProps {
  title: string;
  subtitle: string;
}

export function AuthHeader({ title, subtitle }: AuthHeaderProps) {
  return (
    <div className="auth-header">
      <h1 className="auth-title">{title}</h1>
      <p className="auth-subtitle">{subtitle}</p>
    </div>
  );
}

interface AuthFieldProps extends React.InputHTMLAttributes<HTMLInputElement> {
  id: string;
  label: string;
  error?: boolean;
  errorMessage?: string;
  /** Texto de ajuda exibido quando não há erro. */
  hint?: React.ReactNode;
  /** Conteúdo à direita dentro do campo (ex.: botão de mostrar senha). */
  endAdornment?: React.ReactNode;
}

export function AuthField({
  id,
  label,
  error = false,
  errorMessage,
  hint,
  endAdornment,
  className,
  ...inputProps
}: AuthFieldProps) {
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  const showError = error && Boolean(errorMessage);
  const describedBy = showError ? errorId : hint ? hintId : undefined;
  const classes = ['auth-input', endAdornment ? 'auth-input--with-end' : '', className ?? '']
    .filter(Boolean)
    .join(' ');

  return (
    <div className="auth-field">
      <label className="auth-label" htmlFor={id}>
        {label}
      </label>
      <div className="auth-input-wrap">
        <input
          id={id}
          className={classes}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          {...inputProps}
        />
        {endAdornment ? <div className="auth-input-end">{endAdornment}</div> : null}
      </div>
      {showError ? (
        <p id={errorId} className="auth-field-error" role="alert">
          {errorMessage}
        </p>
      ) : hint ? (
        <div id={hintId} className="auth-field-hint">
          {hint}
        </div>
      ) : null}
    </div>
  );
}

type PasswordFieldProps = Omit<AuthFieldProps, 'type' | 'endAdornment'>;

/** Campo de senha com botão para mostrar/ocultar. */
export function PasswordField(props: PasswordFieldProps) {
  const [visible, setVisible] = React.useState(false);
  return (
    <AuthField
      {...props}
      type={visible ? 'text' : 'password'}
      autoCapitalize="none"
      autoCorrect="off"
      spellCheck={false}
      endAdornment={
        <button
          type="button"
          className="auth-icon-btn"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? 'Ocultar senha' : 'Mostrar senha'}
          aria-pressed={visible}
          aria-controls={props.id}
          title={visible ? 'Ocultar senha' : 'Mostrar senha'}
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      }
    />
  );
}

/** Lista das regras de senha, marcando em tempo real as que já foram atendidas. */
export function PasswordChecklist({ password, showInvalid = false }: { password: string; showInvalid?: boolean }) {
  return (
    <ul className="auth-checklist" aria-label="Requisitos da senha">
      {PASSWORD_RULES.map((rule) => {
        const ok = rule.test(password);
        const state = ok ? ' is-ok' : showInvalid ? ' is-invalid' : '';
        return (
          <li key={rule.id} className={`auth-checklist-item${state}`}>
            <span className="auth-checklist-dot" aria-hidden="true">
              {ok ? <Check size={11} strokeWidth={3.5} /> : null}
            </span>
            <span>{rule.label}</span>
            <span className="sr-only">{ok ? '(atendido)' : '(pendente)'}</span>
          </li>
        );
      })}
    </ul>
  );
}

interface AuthCheckboxProps extends React.InputHTMLAttributes<HTMLInputElement> {
  id: string;
  label: string;
}

export function AuthCheckbox({ id, label, ...inputProps }: AuthCheckboxProps) {
  return (
    <label className="auth-checkbox-label" htmlFor={id}>
      <input id={id} type="checkbox" className="auth-checkbox-input" {...inputProps} />
      <span>{label}</span>
    </label>
  );
}

interface AuthPrimaryButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  children: React.ReactNode;
  loading?: boolean;
}

export function AuthPrimaryButton({ children, loading = false, disabled, ...buttonProps }: AuthPrimaryButtonProps) {
  return (
    <button
      type="submit"
      className="auth-btn-primary"
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...buttonProps}
    >
      {loading ? <span className="auth-spinner" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

interface AuthGoogleButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  children?: React.ReactNode;
}

export function AuthGoogleButton({
  children = 'Entrar com Google',
  ...buttonProps
}: AuthGoogleButtonProps) {
  return (
    <button type="button" className="auth-btn-secondary" {...buttonProps}>
      <GoogleIcon />
      <span>{children}</span>
    </button>
  );
}

export function AuthDivider({ label = 'ou' }: { label?: string }) {
  return <div className="auth-divider">{label}</div>;
}

interface AuthAlertProps {
  variant: 'success' | 'error' | 'info';
  children: React.ReactNode;
}

export function AuthAlert({ variant, children }: AuthAlertProps) {
  return (
    <div
      className={`auth-alert auth-alert--${variant}`}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      {children}
    </div>
  );
}
