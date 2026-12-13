import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { mascarar } from './mascaras';
import { EstadoNota } from './notas';
import { Pagina, semVazios } from './produtos';
import { FormaPagamento } from './vendas';

// ---------- F1 / F2 ----------

export type SituacaoConta = 'ABERTA' | 'VENCE_HOJE' | 'ATRASADA' | 'PAGA';
export type FiltroSituacao = 'ABERTAS' | 'ATRASADAS' | 'PAGAS' | 'TODAS';

export interface Conta {
  id: number;
  vencimento: string;
  valor: number;
  descricao: string | null;
  numero: string | null;
  fornecedor_id: number | null;
  fornecedor_nome: string | null;
  nota_id: number | null;
  nota_numero: string | null;
  parcela_de: string | null;
  manual: boolean;
  situacao: SituacaoConta;
  dias_atraso: number;
  paga_em: string | null;
  /** Numa conta em aberto: o que já foi pago em partes. */
  valor_pago: number | null;
  /** Quanto ainda falta pagar (0 se paga). */
  falta: number;
  forma_pagamento: FormaPagamento | null;
  observacao: string | null;
}

export interface ResumoContas {
  a_vencer_7_dias: { valor: number; quantidade: number };
  vencem_hoje: { valor: number; quantidade: number };
  atrasadas: { valor: number; quantidade: number };
  pagas_no_mes: { valor: number; quantidade: number };
}

export interface FiltroContas {
  situacao?: FiltroSituacao;
  fornecedor_id?: number | null;
  origem?: 'NOTA' | 'MANUAL' | '';
  de?: string;
  ate?: string;
  q?: string;
  pagina?: number;
  por_pagina?: number;
}

/** Formas do pagamento de conta (F2): inclui boleto e transferência. */
export const FORMAS_CONTA: FormaPagamento[] = ['PIX', 'BOLETO', 'DINHEIRO', 'TRANSFERENCIA', 'DEBITO', 'CREDITO', 'OUTRO'];

// ---------- F4 ----------

export type TipoLancamento = 'RECEITA' | 'DESPESA';
export type OrigemLancamento = 'VENDA' | 'PAGAMENTO' | 'ESTORNO' | 'MANUAL';

export const NOME_ORIGEM: Record<OrigemLancamento | 'PREVISTO', string> = {
  VENDA: 'Venda',
  PAGAMENTO: 'Conta paga',
  ESTORNO: 'Estorno',
  MANUAL: 'Manual',
  PREVISTO: 'Previsto',
};

export interface Lancamento {
  id: number;
  tipo: TipoLancamento;
  valor: number;
  data: string;
  descricao: string;
  categoria: string;
  forma_pagamento: FormaPagamento | null;
  origem: OrigemLancamento;
  venda_id: number | null;
  parcela_id: number | null;
  estorno_de_id: number | null;
  estornado: boolean;
  travado: boolean;
  observacao: string | null;
}

export interface NovoLancamento {
  tipo: TipoLancamento;
  descricao: string;
  valor: number;
  data: string | null;
  categoria: string;
  forma_pagamento: FormaPagamento | null;
  observacao: string | null;
}

// ---------- F3 ----------

export interface DiaFluxo {
  dia: string;
  entradas: number;
  saidas: number;
  saidas_previstas: number;
}

export interface LinhaFluxo {
  data: string;
  descricao: string;
  categoria: string;
  origem: OrigemLancamento | 'PREVISTO';
  entrada: number;
  saida: number;
  saldo: number;
  lancamento_id: number | null;
  parcela_id: number | null;
  venda_id: number | null;
}

export interface Fluxo {
  de: string;
  ate: string;
  saldo_inicial: number;
  entradas: number;
  saidas: number;
  saldo_periodo: number;
  previsto_saidas: number;
  saldo_previsto: number;
  dias: DiaFluxo[];
  movimentos: LinhaFluxo[];
}

@Service()
export class FinanceiroService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/financeiro`;

  contas(filtro: FiltroContas): Observable<Pagina<Conta>> {
    return this.http.get<Pagina<Conta>>(`${this.url}/contas`, { params: semVazios(filtro) });
  }
  resumo(): Observable<ResumoContas> {
    return this.http.get<ResumoContas>(`${this.url}/contas/resumo`);
  }
  novaConta(c: { descricao: string; vencimento: string; valor: number; fornecedor_id: number | null; numero: string | null; observacao: string | null }): Observable<Conta> {
    return this.http.post<Conta>(`${this.url}/contas`, c);
  }
  pagar(id: number, p: { data: string | null; valor_pago: number | null; forma_pagamento: FormaPagamento; observacao: string | null; quitar: boolean }): Observable<Conta> {
    return this.http.post<Conta>(`${this.url}/contas/${id}/pagar`, p);
  }
  reabrir(id: number, motivo: string | null): Observable<Conta> {
    return this.http.post<Conta>(`${this.url}/contas/${id}/reabrir`, { motivo });
  }
  lancamentos(filtro: { tipo?: string; q?: string; pagina?: number; por_pagina?: number }): Observable<Pagina<Lancamento>> {
    return this.http.get<Pagina<Lancamento>>(`${this.url}/lancamentos`, { params: semVazios(filtro) });
  }
  categorias(): Observable<string[]> {
    return this.http.get<string[]>(`${this.url}/categorias`);
  }
  lancar(l: NovoLancamento): Observable<Lancamento> {
    return this.http.post<Lancamento>(`${this.url}/lancamentos`, l);
  }
  estornar(id: number, motivo: string | null): Observable<Lancamento> {
    return this.http.post<Lancamento>(`${this.url}/lancamentos/${id}/estornar`, { motivo });
  }
  fluxo(f: { de?: string; ate?: string; previsto: boolean; grupo?: 'VENDAS' | 'CONTAS' }): Observable<Fluxo> {
    return this.http.get<Fluxo>(`${this.url}/fluxo`, { params: semVazios({ ...f, previsto: f.previsto ? 'true' : 'false' }) });
  }
}

// ---------- S1 / S2 ----------

export interface FornecedorLinha {
  id: number;
  nome: string;
  apelido: string | null;
  cnpj: string;
  produtos_vinculados: number;
  notas: number;
  ultima_nota_id: number | null;
  ultima_nota_numero: string | null;
  ultima_nota_em: string | null;
  primeira_nota_em: string | null;
  contas_abertas: number;
  proximo_vencimento: string | null;
}

export interface VinculoFornecedor {
  id: number;
  codigo_fornecedor: string;
  produto_id: number;
  produto_nome: string;
  unidade_venda: string;
  fator_conversao: number;
  ultimo_custo: number | null;
}

export interface NotaFornecedor {
  id: number;
  numero: string | null;
  emitida_em: string | null;
  recebida_em: string;
  estado: EstadoNota;
  valor_total: number | null;
}

/** "12345678000190" → "12.345.678/0001-90". */
export function formatarCnpj(cnpj: string): string {
  return cnpj.length === 14 ? `${cnpj.slice(0, 2)}.${cnpj.slice(2, 5)}.${cnpj.slice(5, 8)}/${cnpj.slice(8, 12)}-${cnpj.slice(12)}` : cnpj;
}

@Service()
export class FornecedoresService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/fornecedores`;

  listar(q: string, pagina = 1): Observable<Pagina<FornecedorLinha>> {
    return this.http.get<Pagina<FornecedorLinha>>(this.url, { params: semVazios({ q, pagina, por_pagina: 50 }) });
  }
  detalhe(id: number): Observable<FornecedorLinha> {
    return this.http.get<FornecedorLinha>(`${this.url}/${id}`);
  }
  apelido(id: number, apelido: string | null): Observable<FornecedorLinha> {
    return this.http.patch<FornecedorLinha>(`${this.url}/${id}`, { apelido });
  }
  vinculos(id: number): Observable<VinculoFornecedor[]> {
    return this.http.get<VinculoFornecedor[]>(`${this.url}/${id}/vinculos`);
  }
  fator(id: number, vinculo: number, fator: number): Observable<VinculoFornecedor> {
    return this.http.patch<VinculoFornecedor>(`${this.url}/${id}/vinculos/${vinculo}`, { fator_conversao: fator });
  }
  removerVinculo(id: number, vinculo: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}/vinculos/${vinculo}`);
  }
  notas(id: number): Observable<NotaFornecedor[]> {
    return this.http.get<NotaFornecedor[]>(`${this.url}/${id}/notas`);
  }
  contas(id: number): Observable<Conta[]> {
    return this.http.get<Conta[]>(`${this.url}/${id}/contas`);
  }
}
