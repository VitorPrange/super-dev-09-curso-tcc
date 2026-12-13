import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { ModoEntrada } from './notas';
import { Pagina, ProdutoLido, semVazios } from './produtos';

export type FormaPagamento = 'PIX' | 'DINHEIRO' | 'DEBITO' | 'CREDITO' | 'BOLETO' | 'TRANSFERENCIA' | 'OUTRO';

export const NOME_FORMA: Record<FormaPagamento, string> = {
  PIX: 'Pix',
  DINHEIRO: 'Dinheiro',
  DEBITO: 'Cartão de débito',
  CREDITO: 'Cartão de crédito',
  BOLETO: 'Boleto',
  TRANSFERENCIA: 'Transferência',
  OUTRO: 'Outro',
};

/** D15: formas aceitas na venda rápida. */
export const FORMAS_VENDA: FormaPagamento[] = ['DINHEIRO', 'PIX', 'DEBITO', 'CREDITO', 'OUTRO'];

/** C4: tipo de nota marcado na venda. O PAM ainda não emite a nota na SEFAZ. */
export type DocumentoVenda = 'NFCE' | 'NFE';

export const NOME_DOCUMENTO: Record<DocumentoVenda, string> = { NFCE: 'NFC-e', NFE: 'NF-e' };

export interface VendaSaida {
  id: number;
  total: number;
  forma_pagamento: FormaPagamento | null;
  parcelas: number | null;
  /** Nulo nas vendas feitas antes de existir a escolha. */
  documento: DocumentoVenda | null;
  observacao: string | null;
  em: string;
  qtd_itens: number;
  itens: { produto_id: number; produto_nome: string; unidade_venda: string; quantidade: number; preco_unitario: number; subtotal: number }[];
  estornada_em: string | null;
  estorno_motivo: string | null;
}

export interface ConfigEstoque {
  modo_entrada_estoque: ModoEntrada;
  permitir_saldo_negativo: boolean;
  pedir_forma_pagamento: boolean;
  estoque_minimo_padrao: number;
  quantidade_inteira: boolean;
  documento_venda: DocumentoVenda;
}

/** Preço da linha em centavos, arredondado como no servidor (conta em milésimos: 0,690 × 14,50 não perde o meio centavo). */
export function subtotal(quantidade: number, precoVenda: number): number {
  return Math.round((Math.round(quantidade * 1000) * precoVenda) / 1000);
}

@Service()
export class VendasService {
  private readonly http = inject(HttpClient);

  porCodigo(codigo: string): Observable<ProdutoLido> {
    return this.http.get<ProdutoLido>(`${API_URL}/produtos/codigo/${encodeURIComponent(codigo)}`);
  }
  vender(corpo: {
    itens: { produto_id: number; quantidade: number }[];
    forma_pagamento: FormaPagamento | null;
    parcelas: number | null;
    observacao: string | null;
  }): Observable<VendaSaida> {
    return this.http.post<VendaSaida>(`${API_URL}/vendas`, corpo);
  }
  /** Venda só com o valor, sem itens e sem mexer no estoque (ex.: fiado pago no fim do mês). */
  venderSoValor(corpo: { valor: number; forma_pagamento: FormaPagamento | null; parcelas: number | null; observacao: string | null }): Observable<VendaSaida> {
    return this.http.post<VendaSaida>(`${API_URL}/vendas/so-valor`, corpo);
  }
  detalhe(id: number): Observable<VendaSaida> {
    return this.http.get<VendaSaida>(`${API_URL}/vendas/${id}`);
  }
  hoje(): Observable<Pagina<VendaSaida>> {
    return this.http.get<Pagina<VendaSaida>>(`${API_URL}/vendas`, { params: { por_pagina: 50 } });
  }
  estornar(id: number, motivo: string | null): Observable<VendaSaida> {
    return this.http.post<VendaSaida>(`${API_URL}/vendas/${id}/estornar`, { motivo });
  }
}

// ---------- Estoque (P4, P5, P6, C4) ----------

export type TipoMovimento = 'ENTRADA_NOTA' | 'SAIDA_VENDA' | 'SAIDA_MANUAL' | 'AJUSTE' | 'PERDA' | 'SALDO_INICIAL' | 'ESTORNO';

export const NOME_MOVIMENTO: Record<TipoMovimento, string> = {
  ENTRADA_NOTA: 'Entrada por nota',
  SAIDA_VENDA: 'Saída por leitor (venda)',
  SAIDA_MANUAL: 'Saída manual',
  AJUSTE: 'Ajuste',
  PERDA: 'Perda',
  SALDO_INICIAL: 'Saldo inicial',
  ESTORNO: 'Estorno',
};

export interface Movimento {
  id: number;
  em: string;
  produto_id: number;
  produto_nome: string;
  unidade_venda: string;
  tipo: TipoMovimento;
  quantidade: number;
  saldo_apos: number;
  motivo: string | null;
  observacao: string | null;
  nota_id: number | null;
  nota_numero: string | null;
  venda_id: number | null;
  usuario_nome: string | null;
}

/** Pelo sinal da quantidade: um ajuste pode ser entrada ou saída. */
export type Sentido = 'ENTRADA' | 'SAIDA';

export interface TotaisMovimento {
  entradas: number;
  saidas: number;
  qtd_entradas: number;
  qtd_saidas: number;
}

export interface FiltroMovimentos {
  produto_id?: number;
  tipo?: TipoMovimento;
  sentido?: Sentido;
  de?: string;
  ate?: string;
  q?: string;
  pagina?: number;
  por_pagina?: number;
}

export const MOTIVOS_AJUSTE = ['Contagem', 'Perda', 'Avaria', 'Vencimento', 'Outro'] as const;
export const MOTIVOS_SAIDA = ['Perda', 'Uso interno', 'Devolução ao fornecedor', 'Avaria', 'Vencimento', 'Outro'] as const;

@Service()
export class EstoqueService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/estoque`;

  movimentacoes(filtro: FiltroMovimentos): Observable<Pagina<Movimento>> {
    return this.http.get<Pagina<Movimento>>(`${this.url}/movimentacoes`, { params: semVazios(filtro) });
  }
  /** Quanto entrou e saiu de um produto no período. */
  totais(filtro: { produto_id: number; de?: string; ate?: string }): Observable<TotaisMovimento> {
    return this.http.get<TotaisMovimento>(`${this.url}/movimentacoes/totais`, { params: semVazios(filtro) });
  }
  exportarMovimentacoes(filtro: FiltroMovimentos): Observable<Blob> {
    const { pagina: _p, por_pagina: _pp, ...resto } = filtro;
    return this.http.get(`${this.url}/movimentacoes/exportar`, { params: semVazios(resto), responseType: 'blob' });
  }
  ajustar(itens: { produto_id: number; contado: number; motivo: string }[], observacao: string | null): Observable<{ movimentos: number }> {
    return this.http.post<{ movimentos: number }>(`${this.url}/ajuste`, { itens, observacao, autorizado: true });
  }
  saida(itens: { produto_id: number; quantidade: number; motivo: string; observacao: string | null }[]): Observable<{ movimentos: number }> {
    return this.http.post<{ movimentos: number }>(`${this.url}/saida`, { itens });
  }
  config(): Observable<ConfigEstoque> {
    return this.http.get<ConfigEstoque>(`${API_URL}/config/estoque`);
  }
  salvarConfig(c: ConfigEstoque): Observable<ConfigEstoque> {
    return this.http.put<ConfigEstoque>(`${API_URL}/config/estoque`, c);
  }
}

// ---------- Pix (C9 e QR code na venda) ----------

export type TipoChavePix = 'CPF' | 'CNPJ' | 'TELEFONE' | 'EMAIL' | 'ALEATORIA';

export interface ConfigPix {
  pix_tipo_chave: TipoChavePix | null;
  pix_chave: string | null;
  pix_nome: string | null;
  pix_cidade: string | null;
}

/** QR code de Pix estático com o valor; `valor` em centavos. */
export interface CobrancaPix {
  copia_e_cola: string;
  imagem: string;
  valor: number;
  nome: string;
  cidade: string;
  chave: string;
}

@Service()
export class PixService {
  private readonly http = inject(HttpClient);

  config(): Observable<ConfigPix> {
    return this.http.get<ConfigPix>(`${API_URL}/config/pix`);
  }
  salvar(dados: ConfigPix): Observable<ConfigPix> {
    return this.http.put<ConfigPix>(`${API_URL}/config/pix`, dados);
  }
  cobranca(valor: number): Observable<CobrancaPix> {
    return this.http.get<CobrancaPix>(`${API_URL}/config/pix/cobranca`, { params: { valor } });
  }
}

/**
 * Máscara da chave Pix enquanto digita, conforme o tipo: CPF 000.000.000-00, CNPJ 00.000.000/0000-00,
 * celular (00) 00000-0000 e chave aleatória 8-4-4-4-12. E-mail fica como digitado (sem espaços).
 * A chave salva (+5547999990000) também passa por aqui para aparecer formatada.
 */
export function mascaraChavePix(tipo: TipoChavePix | null, texto: string): string {
  const digitos = texto.replace(/\D/g, '');
  const montar = (d: string, partes: [number, string][]): string => {
    let saida = '';
    let i = 0;
    for (const [tam, antes] of partes) {
      if (i >= d.length) break;
      saida += (i > 0 || antes === '(' ? antes : '') + d.slice(i, i + tam);
      i += tam;
    }
    return saida;
  };
  switch (tipo) {
    case 'CPF':
      return montar(digitos.slice(0, 11), [[3, ''], [3, '.'], [3, '.'], [2, '-']]);
    case 'CNPJ':
      return montar(digitos.slice(0, 14), [[2, ''], [3, '.'], [3, '.'], [4, '/'], [2, '-']]);
    case 'TELEFONE': {
      // Chave salva vem como +55DDDNÚMERO; tira o 55 para mostrar só DDD + número.
      const d = (texto.trim().startsWith('+55') ? digitos.slice(2) : digitos).slice(0, 11);
      const fixo = d.length <= 10; // 8 dígitos depois do DDD: (47) 3333-0000
      return montar(d, [[2, '('], [fixo ? 4 : 5, ') '], [4, '-']]);
    }
    case 'ALEATORIA': {
      const hex = texto.toLowerCase().replace(/[^0-9a-f]/g, '').slice(0, 32);
      return [8, 4, 4, 4, 12].reduce<{ s: string[]; i: number }>(
        (acc, tam) => (acc.i < hex.length ? { s: [...acc.s, hex.slice(acc.i, acc.i + tam)], i: acc.i + tam } : acc),
        { s: [], i: 0 },
      ).s.join('-');
    }
    case 'EMAIL':
      return texto.replace(/\s/g, '').slice(0, 77);
    default:
      return texto;
  }
}
