import CssBaseline from '@mui/material/CssBaseline';
import Stack from '@mui/material/Stack';
import { styled } from '@mui/material/styles';
import AppTheme from "@/shared-theme/AppTheme";
import ColorModeSelect from "@/shared-theme/ColorModeSelect";
import SignInCard from './components/SignInCard';
import Content from './components/Content';

const AuthShell = styled(Stack)(({ theme }) => ({
  position: 'relative',
  minHeight: '100dvh',
  justifyContent: 'center',
  overflowY: 'auto',
  padding: theme.spacing(2),
  [theme.breakpoints.up('sm')]: {
    padding: theme.spacing(4),
  },
  '&::before': {
    content: '""',
    display: 'block',
    position: 'fixed',
    zIndex: -1,
    inset: 0,
    backgroundImage:
      'radial-gradient(ellipse at 25% 20%, hsla(217, 91%, 60%, 0.14), transparent 55%), radial-gradient(ellipse at 80% 80%, hsla(190, 90%, 50%, 0.10), transparent 55%), linear-gradient(180deg, hsl(210, 40%, 98%), hsl(0, 0%, 100%))',
    backgroundRepeat: 'no-repeat',
    ...theme.applyStyles('dark', {
      backgroundImage:
        'radial-gradient(ellipse at 25% 20%, hsla(217, 91%, 45%, 0.24), transparent 55%), radial-gradient(ellipse at 80% 80%, hsla(195, 85%, 40%, 0.16), transparent 55%), linear-gradient(180deg, hsl(222, 47%, 7%), hsl(224, 42%, 4%))',
    }),
  },
}));

export default function SignInSide(props) {
  return (
    <AppTheme {...props}>
      <CssBaseline enableColorScheme />
      <AuthShell>
        <ColorModeSelect
          sx={{ position: 'fixed', top: '1rem', right: '1rem', zIndex: 10 }}
        />
        <Stack
          direction={{ xs: 'column-reverse', md: 'row' }}
          sx={{
            justifyContent: 'center',
            alignItems: 'center',
            gap: { xs: 5, md: 10 },
            m: 'auto',
            width: '100%',
            maxWidth: '1120px',
            py: { xs: 6, md: 2 },
            position: 'relative',
            zIndex: 1,
          }}
        >
          <Content mode="signin" />
          <SignInCard />
        </Stack>
      </AuthShell>
    </AppTheme>
  );
}
