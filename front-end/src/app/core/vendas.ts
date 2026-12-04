import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { ModoEntrada } from './notas';
import { Pagina, ProdutoLinha, semVazios } from './produtos';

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

export interface VendaSaida {
  id: number;
  total: number;
  forma_pagamento: FormaPagamento | null;
  parcelas: number | null;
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
}

@Service()
export class VendasService {
  private readonly http = inject(HttpClient);

  porCodigo(codigo: string): Observable<ProdutoLinha> {
    return this.http.get<ProdutoLinha>(`${API_URL}/produtos/codigo/${encodeURIComponent(codigo)}`);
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

export interface FiltroMovimentos {
  produto_id?: number;
  tipo?: TipoMovimento;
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
