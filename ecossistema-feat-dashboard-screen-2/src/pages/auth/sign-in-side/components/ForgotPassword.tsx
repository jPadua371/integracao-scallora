import * as React from 'react';
import { AuthField } from '../../components/AuthPrimitives';

interface ForgotPasswordProps {
  open: boolean;
  handleClose: () => void;
}

export default function ForgotPassword({ open, handleClose }: ForgotPasswordProps) {
  React.useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        handleClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, handleClose]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="auth-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="forgot-password-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          handleClose();
        }
      }}
    >
      <form
        className="auth-modal-panel"
        onSubmit={(event: React.FormEvent<HTMLFormElement>) => {
          event.preventDefault();
          handleClose();
        }}
      >
        <h2 id="forgot-password-title" className="auth-modal-title">
          Redefinir senha
        </h2>
        <p className="auth-modal-desc">
          Informe o e-mail da sua conta para receber as instruções de recuperação de senha.
        </p>

        <AuthField
          id="forgot-email"
          name="email"
          type="email"
          label="E-mail"
          placeholder="suaconta@email.com"
          autoComplete="email"
          autoFocus
          required
        />

        <div className="auth-modal-actions">
          <button
            type="button"
            className="auth-btn-inline-secondary"
            onClick={handleClose}
          >
            Cancelar
          </button>
          <button type="submit" className="auth-btn-inline-primary">
            Continuar
          </button>
        </div>
      </form>
    </div>
  );
}
