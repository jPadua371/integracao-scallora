/**
 * Validações das telas de autenticação.
 * As regras de senha espelham o backend (AUTH_PASSWORD_VALIDATORS do Django):
 * mínimo de 8 caracteres, não só números, pelo menos um número e um caractere especial.
 */

// Local: caracteres permitidos em e-mail, sem ponto no início/fim nem "..".
// Domínio: rótulos alfanuméricos (hífen no meio) + TLD com 2 ou mais letras.
const EMAIL_RE =
  /^(?!\.)(?!.*\.\.)[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+(?<!\.)@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,}$/;

export function normalizeEmail(value: string): string {
  return value.trim().toLowerCase();
}

/** Retorna a mensagem de erro, ou "" quando o e-mail é válido. */
export function validateEmail(value: string): string {
  const email = normalizeEmail(value);
  if (!email) return "Informe seu e-mail.";
  if (email.length > 254 || !EMAIL_RE.test(email)) {
    return "Informe um e-mail válido, por exemplo nome@gmail.com.";
  }
  return "";
}

const DOMAIN_TYPOS: Record<string, string> = {
  "gmal.com": "gmail.com",
  "gmial.com": "gmail.com",
  "gmai.com": "gmail.com",
  "gmail.co": "gmail.com",
  "gmail.con": "gmail.com",
  "gmail.com.br": "gmail.com",
  "gamil.com": "gmail.com",
  "hotmial.com": "hotmail.com",
  "hotmai.com": "hotmail.com",
  "hotmail.con": "hotmail.com",
  "hotmail.co": "hotmail.com",
  "outlok.com": "outlook.com",
  "outlook.con": "outlook.com",
  "yaho.com": "yahoo.com",
  "yahoo.con": "yahoo.com",
  "yahoo.com.b": "yahoo.com.br",
  "icloud.con": "icloud.com",
};

/** Sugere a correção de domínios digitados errado (ex.: gmial.com). */
export function suggestEmail(value: string): string | null {
  const email = normalizeEmail(value);
  const at = email.lastIndexOf("@");
  if (at < 1) return null;
  const fix = DOMAIN_TYPOS[email.slice(at + 1)];
  return fix ? `${email.slice(0, at)}@${fix}` : null;
}

export interface PasswordRule {
  id: string;
  label: string;
  test: (password: string) => boolean;
}

export const PASSWORD_RULES: PasswordRule[] = [
  { id: "length", label: "Pelo menos 8 caracteres", test: (p) => p.length >= 8 },
  { id: "number", label: "Um número", test: (p) => /\d/.test(p) },
  {
    id: "special",
    label: "Um caractere especial (!@#$…)",
    test: (p) => /[^\p{L}\p{N}\s]/u.test(p),
  },
  { id: "letters", label: "Não pode ser só números", test: (p) => p.length > 0 && !/^\d+$/.test(p) },
];

/** Retorna a primeira regra não atendida, ou "" quando a senha é válida. */
export function validateNewPassword(password: string): string {
  if (!password) return "Crie uma senha.";
  const failed = PASSWORD_RULES.find((rule) => !rule.test(password));
  return failed ? `A senha precisa ter: ${failed.label.toLowerCase()}.` : "";
}
