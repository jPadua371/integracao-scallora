# Scallora Desktop

Aplicativo Windows em PySide6 para acessar a API do Django, acompanhar produtos e execuções, controlar a Central Magalu e executar localmente o coletor Mercado Livre anexado.

## Build

Requisitos: Windows 10/11 e Google Chrome instalado. Python 3.12 é recomendado; o script tenta usar essa versão e, se não estiver instalada, tenta o Python padrão detectado pelo launcher (por exemplo, 3.14).

1. Abra esta pasta no Windows.
2. Execute `build_windows.bat`. O script procura Python 3.12 primeiro e usa `py -3` ou `python` como alternativa.
3. Se a instalação de dependências falhar por indisponibilidade de wheels para sua versão do Python, instale Python 3.12 e repita o build.
4. Aguarde a instalação das dependências e a compilação.
5. Execute `dist/Scallora/Scallora.exe`.
6. Distribua a pasta completa `dist/Scallora/`.

O coletor Mercado Livre utiliza `channel="chrome"`; por isso o Chrome instalado é necessário. O perfil persistente do navegador fica em `%LOCALAPPDATA%\Scallora\mercado_livre\ml_session_cache`.

## Conexão

Informe a URL do Django no login. Para desenvolvimento local: `http://127.0.0.1:8000`. Para servidor remoto, use HTTPS. O aplicativo não grava a senha; quando o backend do Windows oferece suporte, o token é salvo pelo `keyring` no Gerenciador de Credenciais. Se o armazenamento seguro não estiver disponível, a sessão permanece apenas na memória daquela execução.

## Limitações operacionais da versão inicial

- A Central Magalu chama o controlador Magalu existente por meio da API Django. Portanto, o processo Selenium Magalu executa na máquina/processo que hospeda o Django e precisa ter o Chrome remoto na porta configurada em `magalu_bot/config/config.py`. Em uma hospedagem como Render, essa configuração não torna o Chrome do computador do usuário acessível; use Django e Chrome no mesmo computador ou configure um worker local/remoto dedicado antes de operar Magalu em produção.
- O coletor Mercado Livre é executado no computador do usuário. O arquivo `integrations/mercado_livre/mercado_livre_busca.py` inclui a leitura de centavos e roda em processo filho do próprio executável.
- O parser do coletor Mercado Livre foi atualizado para ler a fração e o elemento de centavos (`.andes-money-amount__cents`), formatar a saída brasileira e converter para `Decimal` antes da ingestão. Quando o preço ou centavos não estão disponíveis, não estima nem grava valor. A rotina foi testada com saídas simuladas; o seletor ainda exige conferência em amostras reais da página atual. Não é API oficial nem garante estabilidade do HTML do marketplace.o.
- O script Mercado Livre não produz link oficial de afiliado. Os produtos entram como `REVISAR`, sem link afiliado; o usuário deve completar a associação pelo fluxo oficial de afiliados.
- Parar forçadamente uma busca Mercado Livre encerra o processo filho. Se o Chrome continuar aberto, feche-o manualmente; o perfil persistente permanece.

Consulte `../docs/IMPLEMENTACAO_DESKTOP.md` para a arquitetura e o passo a passo completo.

## Verificação em duas etapas

Quando a conta do site tiver TOTP ativado, o primeiro login em uma instalação desktop exige senha e código de seis dígitos do aplicativo autenticador. Após a validação, o servidor emite um token vinculado a um registro de dispositivo desktop. O aplicativo guarda o token no Gerenciador de Credenciais do Windows (`keyring`); a próxima abertura reutiliza esse token sem pedir novamente o TOTP enquanto ele estiver válido. Revogar o dispositivo em **Perfil → Segurança da conta** invalida o token no servidor e força um novo login com senha e TOTP. O código TOTP não é salvo no aplicativo.

A API aplica o mesmo bloqueio persistente de cinco falhas por dez minutos usado pelo login web. A liberação por e-mail remove apenas o bloqueio e não autentica o usuário.


## Atualização da marca Scallora

A versão atual usa `ScalloraDesktop` no Windows Credential Manager, `QSettings("Scallora", "Desktop")` e `%LOCALAPPDATA%\Scallora` para o perfil local Mercado Livre. O namespace do token desktop também foi atualizado no servidor, então faça login novamente após instalar esta versão. Credenciais e perfil do navegador na pasta antiga não são migrados nem apagados automaticamente. Consulte `../docs/RENOMEACAO_SCALLORA.md`.


## Metadados opcionais do catálogo — Issue 11

A API autenticada `POST /api/desktop/products/ingest/` continua aceitando somente o fluxo permitido para Mercado Livre e pode receber, opcionalmente:

- `descricao` ou `description`: texto de até 5.000 caracteres;
- `vendas_count`: inteiro maior ou igual a zero, quando a origem realmente fornecer a contagem.

Se os campos não forem enviados, o backend preserva valores previamente conhecidos e não transforma ausência em zero. `vendas_count=0` é um zero explícito; ausência permanece `null` no JSON de resposta. O endpoint não infere volume de vendas a partir de anúncios, pedidos ou preços.
