import * as React from 'react';
import { useLocation, useNavigate, Link as RouterLink } from 'react-router-dom';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import MuiCard from '@mui/material/Card';
import Checkbox from '@mui/material/Checkbox';
import Divider from '@mui/material/Divider';
import FormLabel from '@mui/material/FormLabel';
import FormControl from '@mui/material/FormControl';
import FormControlLabel from '@mui/material/FormControlLabel';
import Link from '@mui/material/Link';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import { styled } from '@mui/material/styles';
import ForgotPassword from './ForgotPassword';
import { GoogleIcon, ScalloraIcon } from './CustomIcons';
import { login } from '../../../../services/authApi';

const Card = styled(MuiCard)(({ theme }) => ({
  display: 'flex',
  flexDirection: 'column',
  alignSelf: 'center',
  width: '100%',
  padding: theme.spacing(4),
  gap: theme.spacing(2),
  borderRadius: '16px',
  border: '1px solid',
  borderColor: theme.palette.divider,
  backgroundColor: 'rgba(255, 255, 255, 0.92)',
  backdropFilter: 'blur(16px)',
  boxShadow:
    '0 10px 30px -10px rgba(15, 23, 42, 0.12), 0 4px 12px -4px rgba(37, 99, 235, 0.08)',
  [theme.breakpoints.up('sm')]: {
    width: '450px',
  },
  ...theme.applyStyles('dark', {
    backgroundColor: 'rgba(15, 23, 42, 0.78)',
    boxShadow:
      '0 20px 45px -15px rgba(2, 6, 23, 0.8), 0 0 0 1px rgba(59, 130, 246, 0.12)',
  }),
}));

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

  const handleClickOpen = () => {
    setOpen(true);
  };

  const handleClose = () => {
    setOpen(false);
  };

  // Validação isolada, sem mexer em state — retorna se é válido ou não.
  // Assim dá pra chamar dentro do próprio handleSubmit sem depender do
  // timing de atualização do state do React.
  const validateInputs = () => {
    const email = document.getElementById('email') as HTMLInputElement;
    const password = document.getElementById('password') as HTMLInputElement;

    let isValid = true;

    if (!email.value || !/\S+@\S+\.\S+/.test(email.value)) {
      setEmailError(true);
      setEmailErrorMessage('Informe um e-mail válido.');
      isValid = false;
    } else {
      setEmailError(false);
      setEmailErrorMessage('');
    }

    if (!password.value || password.value.length < 6) {
      setPasswordError(true);
      setPasswordErrorMessage('A senha deve ter pelo menos 6 caracteres.');
      isValid = false;
    } else {
      setPasswordError(false);
      setPasswordErrorMessage('');
    }

    return isValid;
  };

  const [submitting, setSubmitting] = React.useState(false);
  const [loginError, setLoginError] = React.useState('');

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    // valida no momento do submit, sem depender do state assíncrono
    if (!validateInputs()) {
      return;
    }

    const data = new FormData(event.currentTarget);
    setSubmitting(true);
    setLoginError('');
    const result = await login(String(data.get('email') ?? ''), String(data.get('password') ?? ''));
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
    <Card variant="outlined">
      <Box sx={{ display: { xs: 'flex', md: 'none' }, alignItems: 'center', gap: 1 }}>
        <ScalloraIcon />
        <Typography
          component="span"
          variant="h5"
          sx={{ fontWeight: 800, letterSpacing: '-0.025em' }}
        >
          Sca
          <Box component="span" sx={{ color: 'primary.main' }}>
            llora
          </Box>
        </Typography>
      </Box>
      <Box>
        <Typography
          component="h1"
          variant="h4"
          sx={{ width: '100%', fontSize: 'clamp(1.75rem, 6vw, 2.05rem)', fontWeight: 700, letterSpacing: '-0.02em' }}
        >
          Entrar
        </Typography>
        <Typography variant="body2" sx={{ color: 'text.secondary', mt: 0.5 }}>
          Acesse sua conta para gerenciar coletas, catálogo e métricas.
        </Typography>
      </Box>
      {locationState?.registered && (
        <Alert severity="success" variant="outlined">
          Conta criada com sucesso! Faça login para acessar seu dashboard.
        </Alert>
      )}
      <Box
        component="form"
        onSubmit={handleSubmit}
        noValidate
        sx={{ display: 'flex', flexDirection: 'column', width: '100%', gap: 2 }}
      >
        <FormControl>
          <FormLabel htmlFor="email">Email</FormLabel>
          <TextField
            key={locationState?.email ?? 'empty'}
            defaultValue={locationState?.email ?? ''}
            error={emailError}
            helperText={emailErrorMessage}
            id="email"
            type="email"
            name="email"
            placeholder="suaconta@email.com"
            autoComplete="email"
            autoFocus={!locationState?.email}
            required
            fullWidth
            variant="outlined"
            color={emailError ? 'error' : 'primary'}
          />
        </FormControl>
        <FormControl>
          <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
            <FormLabel htmlFor="password">Senha</FormLabel>
            <Link
              component="button"
              type="button"
              onClick={handleClickOpen}
              variant="body2"
              sx={{ alignSelf: 'baseline' }}
            >
              Esqueceu sua senha?
            </Link>
          </Box>
          <TextField
            error={passwordError}
            helperText={passwordErrorMessage}
            name="password"
            placeholder="••••••"
            type="password"
            id="password"
            autoComplete="current-password"
            autoFocus={Boolean(locationState?.email)}
            required
            fullWidth
            variant="outlined"
            color={passwordError ? 'error' : 'primary'}
          />
        </FormControl>
        <FormControlLabel
          control={<Checkbox value="remember" color="primary" />}
          label="Lembrar de mim"
        />
        <ForgotPassword open={open} handleClose={handleClose} />
        {loginError && (
          <Typography color="error" variant="body2" role="alert">
            {loginError}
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
            borderRadius: '10px',
            background: 'linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%)',
            boxShadow: '0 6px 18px -6px rgba(37, 99, 235, 0.55)',
            '&:hover': {
              background: 'linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%)',
            },
          }}
        >
          {submitting ? 'Entrando...' : 'Entrar no painel'}
        </Button>
        <Typography sx={{ textAlign: 'center', fontSize: '0.875rem', color: 'text.secondary' }}>
          Não tem uma conta?{' '}
          <span>
            <Link
              component={RouterLink}
              to="/sign-up"
              variant="body2"
              sx={{ alignSelf: 'center', fontWeight: 600 }}
            >
              Cadastre-se
            </Link>
          </span>
        </Typography>
      </Box>
      <Divider sx={{ fontSize: '0.75rem', color: 'text.secondary' }}>ou</Divider>
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Button
          fullWidth
          variant="outlined"
          onClick={() => setLoginError('Login com Google será habilitado em breve. Use seu e-mail e senha.')}
          startIcon={<GoogleIcon />}
          sx={{ borderRadius: '10px', py: 1 }}
        >
          Entrar com Google
        </Button>
      </Box>
    </Card>
  );
}