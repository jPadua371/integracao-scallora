import * as React from 'react';
import '../auth.css';

export function ScalloraLogo() {
  return (
    <div className="auth-logo">
      <svg
        width="24"
        height="24"
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden="true"
      >
        <rect
          x="2"
          y="2"
          width="20"
          height="20"
          rx="5"
          stroke="currentColor"
          strokeWidth="1.75"
        />
        <path
          d="M14.75 8.5C14.1 7.85 13.15 7.5 12 7.5C10.1 7.5 8.75 8.45 8.75 9.8C8.75 11.2 10.05 11.75 12.1 12.15C14.15 12.55 15.25 13.15 15.25 14.55C15.25 15.95 13.85 16.95 11.9 16.95C10.55 16.95 9.4 16.45 8.7 15.65"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
        />
      </svg>
      <span className="auth-logo-text">Scallora</span>
    </div>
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
  'Links rastreados e organizados por campanha',
  'Catálogo atualizado com margem e comissão reais',
  'Métricas diárias sem planilhas paralelas',
];

interface AuthSplitLayoutProps {
  children: React.ReactNode;
  quote?: string;
  benefits?: string[];
}

export function AuthSplitLayout({
  children,
  quote = 'Seus links, suas comissões, num lugar só.',
  benefits = DEFAULT_BENEFITS,
}: AuthSplitLayoutProps) {
  return (
    <div className="auth-root">
      <div className="auth-shell">
        <header className="auth-mobile-header">
          <ScalloraLogo />
        </header>

        <aside className="auth-brand-col" aria-label="Sobre o Scallora">
          <ScalloraLogo />

          <div className="auth-brand-body">
            <h2 className="auth-brand-quote">{quote}</h2>
            <ul className="auth-brand-list">
              {benefits.slice(0, 3).map((item) => (
                <li key={item} className="auth-brand-item">
                  <span className="auth-brand-marker" aria-hidden="true">
                    —
                  </span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          <span className="auth-brand-footer">Operação de afiliados</span>
        </aside>

        <main className="auth-form-col">
          <div className="auth-form-container">{children}</div>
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
}

export function AuthField({
  id,
  label,
  error = false,
  errorMessage,
  className,
  ...inputProps
}: AuthFieldProps) {
  const errorId = `${id}-error`;
  return (
    <div className="auth-field">
      <label className="auth-label" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        className={className ? `auth-input ${className}` : 'auth-input'}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={error && errorMessage ? errorId : undefined}
        {...inputProps}
      />
      {error && errorMessage ? (
        <p id={errorId} className="auth-field-error" role="alert">
          {errorMessage}
        </p>
      ) : null}
    </div>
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
}

export function AuthPrimaryButton({ children, ...buttonProps }: AuthPrimaryButtonProps) {
  return (
    <button type="submit" className="auth-btn-primary" {...buttonProps}>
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
  variant: 'success' | 'error';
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
