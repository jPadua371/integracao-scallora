import * as React from 'react';
import Box from '@mui/material/Box';
import Chip from '@mui/material/Chip';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import AutoGraphRoundedIcon from '@mui/icons-material/AutoGraphRounded';
import BoltRoundedIcon from '@mui/icons-material/BoltRounded';
import InsightsRoundedIcon from '@mui/icons-material/InsightsRounded';
import StorefrontRoundedIcon from '@mui/icons-material/StorefrontRounded';
import scalloraLogoImg from '../../../../assets/imagens/scallora-logo-removebg-preview.png';

const items = [
  {
    icon: <BoltRoundedIcon fontSize="small" />,
    title: 'Coleta automatizada de produtos',
    description:
      'Capture ofertas por categoria ou palavra-chave e centralize links de afiliado em minutos.',
  },
  {
    icon: <StorefrontRoundedIcon fontSize="small" />,
    title: 'Multi-marketplaces em um só lugar',
    description:
      'Conecte Mercado Livre, Magazine Luiza, Amazon e Shopee para acompanhar catálogo e comissão.',
  },
  {
    icon: <AutoGraphRoundedIcon fontSize="small" />,
    title: 'Termômetro financeiro e ROI real',
    description:
      'Monitore lucro líquido, CPA, LTV e metas mensais com indicadores prontos para decisão.',
  },
  {
    icon: <InsightsRoundedIcon fontSize="small" />,
    title: 'Divulgação inteligente por canal',
    description:
      'Organize templates por nicho e dispare ofertas para Telegram e WhatsApp sem esforço.',
  },
];

interface ContentProps {
  mode?: 'signin' | 'signup';
}

export default function Content({ mode = 'signin' }: ContentProps) {
  return (
    <Stack
      sx={{
        flexDirection: 'column',
        alignSelf: 'center',
        gap: 3.5,
        maxWidth: 460,
        width: '100%',
      }}
    >
      <Box sx={{ display: { xs: 'none', md: 'flex' }, flexDirection: 'column', gap: 1.5 }}>
        <Stack direction="row" sx={{ alignItems: 'center', gap: 1.5 }}>
          <Box
            sx={(theme) => ({
              width: 44,
              height: 44,
              borderRadius: '12px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: 'linear-gradient(135deg, rgba(37,99,235,0.14), rgba(6,182,212,0.14))',
              border: '1px solid',
              borderColor: 'rgba(59,130,246,0.28)',
              p: 0.75,
              ...theme.applyStyles('dark', {
                background: 'linear-gradient(135deg, rgba(37,99,235,0.25), rgba(6,182,212,0.18))',
              }),
            })}
          >
            <Box
              component="img"
              src={scalloraLogoImg}
              alt="Logo Scallora"
              sx={{ width: '100%', height: '100%', objectFit: 'contain' }}
            />
          </Box>
          <Box>
            <Typography
              component="span"
              variant="h5"
              sx={{ fontWeight: 800, letterSpacing: '-0.03em', display: 'block', lineHeight: 1.1 }}
            >
              Sca
              <Box component="span" sx={{ color: 'primary.main' }}>
                llora
              </Box>
            </Typography>
            <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 500 }}>
              Inteligência e automação para afiliados
            </Typography>
          </Box>
          <Chip
            label={mode === 'signup' ? 'Novo cadastro' : 'Plataforma Web'}
            size="small"
            color="primary"
            variant="outlined"
            sx={{ ml: 'auto', fontWeight: 600, fontSize: '0.7rem' }}
          />
        </Stack>

        <Typography
          variant="h4"
          sx={{
            fontWeight: 700,
            letterSpacing: '-0.025em',
            lineHeight: 1.2,
            mt: 1,
          }}
        >
          {mode === 'signup'
            ? 'Comece sua operação com dados reais desde o primeiro dia.'
            : 'Transforme links e métricas em escala previsível.'}
        </Typography>
      </Box>

      <Stack sx={{ gap: 2.25 }}>
        {items.map((item, index) => (
          <Stack
            key={index}
            direction="row"
            sx={{
              gap: 2,
              alignItems: 'flex-start',
              p: 1.5,
              borderRadius: '12px',
              transition: 'background-color 180ms ease, border-color 180ms ease',
              border: '1px solid transparent',
              '&:hover': {
                bgcolor: 'action.hover',
                borderColor: 'divider',
              },
            }}
          >
            <Box
              sx={{
                mt: 0.25,
                width: 36,
                height: 36,
                borderRadius: '10px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
                bgcolor: 'rgba(37, 99, 235, 0.1)',
                color: 'primary.main',
                border: '1px solid rgba(37, 99, 235, 0.2)',
              }}
            >
              {item.icon}
            </Box>
            <div>
              <Typography gutterBottom sx={{ fontWeight: 600, fontSize: '0.95rem', mb: 0.25 }}>
                {item.title}
              </Typography>
              <Typography variant="body2" sx={{ color: 'text.secondary', lineHeight: 1.5 }}>
                {item.description}
              </Typography>
            </div>
          </Stack>
        ))}
      </Stack>
    </Stack>
  );
}