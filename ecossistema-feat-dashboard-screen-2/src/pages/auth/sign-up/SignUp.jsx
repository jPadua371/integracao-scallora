import * as React from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import CssBaseline from "@mui/material/CssBaseline";
import FormControlLabel from "@mui/material/FormControlLabel";
import FormLabel from "@mui/material/FormLabel";
import FormControl from "@mui/material/FormControl";
import Link from "@mui/material/Link";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import Stack from "@mui/material/Stack";
import MuiCard from "@mui/material/Card";
import { styled } from "@mui/material/styles";

import AppTheme from "@/shared-theme/AppTheme";
import ColorModeSelect from "@/shared-theme/ColorModeSelect";
import Content from "../sign-in-side/components/Content";
import { ScalloraIcon } from "./components/CustomIcons";
import { register } from "@/services/authApi";

const Card = styled(MuiCard)(({ theme }) => ({
  display: "flex",
  flexDirection: "column",
  alignSelf: "center",
  width: "100%",
  padding: theme.spacing(4),
  gap: theme.spacing(2),
  borderRadius: "16px",
  border: "1px solid",
  borderColor: theme.palette.divider,
  backgroundColor: "rgba(255, 255, 255, 0.92)",
  backdropFilter: "blur(16px)",
  boxShadow:
    "0 10px 30px -10px rgba(15, 23, 42, 0.12), 0 4px 12px -4px rgba(37, 99, 235, 0.08)",
  [theme.breakpoints.up("sm")]: {
    width: "480px",
  },
  ...theme.applyStyles("dark", {
    backgroundColor: "rgba(15, 23, 42, 0.78)",
    boxShadow:
      "0 20px 45px -15px rgba(2, 6, 23, 0.8), 0 0 0 1px rgba(59, 130, 246, 0.12)",
  }),
}));

const SignUpContainer = styled(Stack)(({ theme }) => ({
  position: "relative",
  minHeight: "100dvh",
  justifyContent: "center",
  overflowY: "auto",
  padding: theme.spacing(2),
  [theme.breakpoints.up("sm")]: {
    padding: theme.spacing(4),
  },
  "&::before": {
    content: '""',
    display: "block",
    position: "fixed",
    zIndex: -1,
    inset: 0,
    backgroundImage:
      "radial-gradient(ellipse at 25% 20%, hsla(217, 91%, 60%, 0.14), transparent 55%), radial-gradient(ellipse at 80% 80%, hsla(190, 90%, 50%, 0.10), transparent 55%), linear-gradient(180deg, hsl(210, 40%, 98%), hsl(0, 0%, 100%))",
    backgroundRepeat: "no-repeat",
    ...theme.applyStyles("dark", {
      backgroundImage:
        "radial-gradient(ellipse at 25% 20%, hsla(217, 91%, 45%, 0.24), transparent 55%), radial-gradient(ellipse at 80% 80%, hsla(195, 85%, 40%, 0.16), transparent 55%), linear-gradient(180deg, hsl(222, 47%, 7%), hsl(224, 42%, 4%))",
    }),
  },
}));

export default function SignUp(props) {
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

  const validateInputs = () => {
    const email = document.getElementById("email");
    const password = document.getElementById("password");
    const name = document.getElementById("name");
    const nicho = document.getElementById("nicho");

    let isValid = true;

    if (!email.value || !/\S+@\S+\.\S+/.test(email.value)) {
      setEmailError(true);
      setEmailErrorMessage("Por favor, insira um e-mail válido.");
      isValid = false;
    } else {
      setEmailError(false);
      setEmailErrorMessage("");
    }

    if (!password.value || password.value.length < 6) {
      setPasswordError(true);
      setPasswordErrorMessage("A senha deve ter pelo menos 6 caracteres.");
      isValid = false;
    } else {
      setPasswordError(false);
      setPasswordErrorMessage("");
    }

    if (!name.value || name.value.trim().length < 1) {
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

    return isValid;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!validateInputs()) return;
    const data = new FormData(event.currentTarget);
    const emailValue = String(data.get("email") ?? "").trim().toLowerCase();
    setSubmitting(true);
    setSubmitError("");
    const result = await register(
      String(data.get("name") ?? ""),
      emailValue,
      String(data.get("password") ?? ""),
      {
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
    <AppTheme {...props}>
      <CssBaseline enableColorScheme />
      <SignUpContainer>
        <ColorModeSelect sx={{ position: "fixed", top: "1rem", right: "1rem", zIndex: 10 }} />
        <Stack
          direction={{ xs: "column-reverse", md: "row" }}
          sx={{
            justifyContent: "center",
            alignItems: "center",
            gap: { xs: 5, md: 10 },
            m: "auto",
            width: "100%",
            maxWidth: "1120px",
            py: { xs: 6, md: 2 },
            position: "relative",
            zIndex: 1,
          }}
        >
          <Content mode="signup" />
          <Card variant="outlined">
            <Box sx={{ display: { xs: "flex", md: "none" }, alignItems: "center", gap: 1 }}>
              <ScalloraIcon />
              <Typography
                component="span"
                variant="h5"
                sx={{ fontWeight: 800, letterSpacing: "-0.025em" }}
              >
                Sca
                <Box component="span" sx={{ color: "primary.main" }}>
                  llora
                </Box>
              </Typography>
            </Box>
            <Box>
              <Typography
                component="h1"
                variant="h4"
                sx={{ width: "100%", fontSize: "clamp(1.75rem, 6vw, 2.05rem)", fontWeight: 700, letterSpacing: "-0.02em" }}
              >
                Criar conta
              </Typography>
              <Typography variant="body2" sx={{ color: "text.secondary", mt: 0.5 }}>
                Preencha seus dados para configurar seu perfil no Scallora.
              </Typography>
            </Box>
            <Box
              component="form"
              onSubmit={handleSubmit}
              noValidate
              sx={{ display: "flex", flexDirection: "column", gap: 1.75 }}
            >
              <FormControl>
                <FormLabel htmlFor="name">Nome completo</FormLabel>
                <TextField
                  autoComplete="name"
                  name="name"
                  required
                  fullWidth
                  id="name"
                  placeholder="Seu nome"
                  error={nameError}
                  helperText={nameErrorMessage}
                  color={nameError ? "error" : "primary"}
                />
              </FormControl>
              <FormControl>
                <FormLabel htmlFor="email">E-mail</FormLabel>
                <TextField
                  required
                  fullWidth
                  id="email"
                  placeholder="seu@email.com"
                  name="email"
                  autoComplete="email"
                  variant="outlined"
                  error={emailError}
                  helperText={emailErrorMessage}
                  color={emailError ? "error" : "primary"}
                />
              </FormControl>
              <Box
                sx={{
                  display: "grid",
                  gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
                  gap: 1.75,
                }}
              >
                <FormControl>
                  <FormLabel htmlFor="nicho">Nicho de atuação</FormLabel>
                  <TextField
                    required
                    fullWidth
                    id="nicho"
                    name="nicho"
                    placeholder="Ex: Casa, Tech, Moda"
                    variant="outlined"
                    error={nichoError}
                    helperText={nichoErrorMessage}
                    color={nichoError ? "error" : "primary"}
                  />
                </FormControl>
                <FormControl>
                  <FormLabel htmlFor="telefone">Telefone (opcional)</FormLabel>
                  <TextField
                    fullWidth
                    id="telefone"
                    name="telefone"
                    placeholder="(11) 99999-9999"
                    autoComplete="tel"
                    variant="outlined"
                  />
                </FormControl>
              </Box>
              <FormControl>
                <FormLabel htmlFor="password">Senha</FormLabel>
                <TextField
                  required
                  fullWidth
                  name="password"
                  placeholder="••••••"
                  type="password"
                  id="password"
                  autoComplete="new-password"
                  variant="outlined"
                  error={passwordError}
                  helperText={passwordErrorMessage}
                  color={passwordError ? "error" : "primary"}
                />
              </FormControl>
              <FormControlLabel
                control={<Checkbox value="allowExtraEmails" color="primary" />}
                label="Quero receber atualizações e novidades por e-mail."
              />
              {submitError && (
                <Typography color="error" variant="body2" role="alert">
                  {submitError}
                </Typography>
              )}
              <Button
                type="submit"
                fullWidth
                variant="contained"
                size="large"
                disabled={submitting}
                sx={{
                  mt: 0.5,
                  py: 1.25,
                  fontWeight: 600,
                  borderRadius: "10px",
                  background: "linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%)",
                  boxShadow: "0 6px 18px -6px rgba(37, 99, 235, 0.55)",
                  "&:hover": {
                    background: "linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%)",
                  },
                }}
              >
                {submitting ? "Cadastrando..." : "Criar minha conta"}
              </Button>
            </Box>
            <Typography sx={{ textAlign: "center", fontSize: "0.875rem", color: "text.secondary" }}>
              Já tem uma conta?{" "}
              <Link component={RouterLink} to="/login" variant="body2" sx={{ alignSelf: "center", fontWeight: 600 }}>
                Entrar
              </Link>
            </Typography>
          </Card>
        </Stack>
      </SignUpContainer>
    </AppTheme>
  );
}