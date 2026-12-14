/** A API fica no mesmo endereço das telas. Em desenvolvimento, o proxy.conf.json manda /api para o FastAPI (porta 8000). */
export const API_URL = '/api';

/** Mensagem de erro que a API manda em `detail`; texto padrão quando não houver. */
export function mensagemDeErro(erro: unknown, padrao = 'Não foi possível concluir. Tente de novo.'): string {
  const detail = (erro as { error?: { detail?: unknown } })?.error?.detail;
  if (typeof detail === 'string') return detail;
  const mensagem = (detail as { mensagem?: unknown } | undefined)?.mensagem;
  if (typeof mensagem === 'string') return mensagem;
  if (Array.isArray(detail) && detail.length) return 'Confira os campos destacados.';
  if ((erro as { status?: number })?.status === 0) return 'Sem conexão com o servidor do Pet Agro.';
  return padrao;
}

/** Centavos → "R$ 1.234,56". */
export function reais(centavos: number | null | undefined): string {
  if (centavos == null) return '—';
  return (centavos / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}
