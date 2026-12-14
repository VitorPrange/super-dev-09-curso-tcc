import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { mascarar } from './mascaras';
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

/** C4: tipo de nota marcado na venda. O Pet Agro ainda não emite a nota na SEFAZ. */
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

/** 3 casas, como no estoque: soma de pesos não vira 1,5279999. */
export function arredondarQuantidade(quantidade: number): number {
  return Math.round(quantidade * 1000) / 1000;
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
 * Máscara da chave Pix enquanto digita, conforme o tipo: CPF, CNPJ, celular e chave aleatória (8-4-4-4-12).
 * E-mail fica como digitado (sem espaços). A chave salva (+5547999990000) também passa por aqui para aparecer formatada.
 */
export function mascaraChavePix(tipo: TipoChavePix | null, texto: string): string {
  switch (tipo) {
    case 'CPF':
      return mascarar('cpf', texto);
    case 'CNPJ':
      return mascarar('cnpj', texto);
    case 'TELEFONE':
      return mascarar('telefone', texto);
    case 'ALEATORIA': {
      const hex = texto.toLowerCase().replace(/[^0-9a-f]/g, '').slice(0, 32);
      return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].filter(Boolean).join('-');
    }
    case 'EMAIL':
      return texto.replace(/\s/g, '').slice(0, 77);
    default:
      return texto;
  }
}
