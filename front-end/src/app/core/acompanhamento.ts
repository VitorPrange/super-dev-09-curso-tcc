import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { EstadoNota, NotaLinha } from './notas';
import { Pagina, semVazios } from './produtos';

// ---------- N3 e N4 ----------

export interface Etiqueta {
  produto_id: number;
  nome: string;
  unidade_venda: string;
  preco_antes: number | null;
  preco_novo: number;
  atualizada: boolean;
}

export interface Etiquetas {
  nota_id: number;
  estado: EstadoNota;
  total: number;
  atualizadas: number;
  itens: Etiqueta[];
}

export interface ItemDecidido {
  item_id: number;
  n_item: number;
  x_prod: string;
  produto_id: number | null;
  produto_nome: string | null;
  decisao: string | null;
  preco_antes: number | null;
  preco_depois: number | null;
  entrada: number | null;
}

export interface MovimentoDaNota {
  produto_id: number;
  produto_nome: string;
  quantidade: number;
  saldo_apos: number;
  em: string;
}

export interface Evento {
  em: string | null;
  titulo: string;
  detalhe: string | null;
  feito: boolean;
}

/** "Desfazer preços desta nota": produtos que a nota mudou de preço. `pode` = false se o preço já mudou de novo depois. */
export interface DesfazerPrecos {
  itens: { produto_id: number; nome: string; preco_antes: number; preco_da_nota: number; preco_atual: number; pode: boolean }[];
  total_pode: number;
}

@Service()
export class PosNotaService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/notas`;

  previaDesfazer(nota: number): Observable<DesfazerPrecos> {
    return this.http.get<DesfazerPrecos>(`${this.url}/${nota}/desfazer-precos`);
  }
  desfazerPrecos(nota: number): Observable<DesfazerPrecos> {
    return this.http.post<DesfazerPrecos>(`${this.url}/${nota}/desfazer-precos`, {});
  }

  etiquetas(nota: number): Observable<Etiquetas> {
    return this.http.get<Etiquetas>(`${this.url}/${nota}/etiquetas`);
  }
  marcar(nota: number, produto: number, atualizada: boolean): Observable<Etiquetas> {
    return this.http.patch<Etiquetas>(`${this.url}/${nota}/etiquetas/${produto}`, { atualizada });
  }
  marcarTodas(nota: number): Observable<Etiquetas> {
    return this.http.post<Etiquetas>(`${this.url}/${nota}/etiquetas/todas`, {});
  }
  concluir(nota: number): Observable<Etiquetas> {
    return this.http.post<Etiquetas>(`${this.url}/${nota}/concluir`, {});
  }
  decisoes(nota: number): Observable<ItemDecidido[]> {
    return this.http.get<ItemDecidido[]>(`${this.url}/${nota}/decisoes`);
  }
  estoque(nota: number): Observable<MovimentoDaNota[]> {
    return this.http.get<MovimentoDaNota[]>(`${this.url}/${nota}/estoque`);
  }
  linhaDoTempo(nota: number): Observable<Evento[]> {
    return this.http.get<Evento[]>(`${this.url}/${nota}/linha-do-tempo`);
  }
  xmlUrl(nota: number): string {
    return `${this.url}/${nota}/xml`;
  }
  baixarXml(nota: number): Observable<Blob> {
    return this.http.get(`${this.url}/${nota}/xml`, { responseType: 'blob' });
  }
}

// ---------- H1 ----------

export interface Registro {
  id: number;
  tipo: string;
  descricao: string;
  entidade: string | null;
  entidade_id: number | null;
  antes: Record<string, unknown> | null;
  depois: Record<string, unknown> | null;
  usuario_nome: string | null;
  em: string;
  dia: string;
}

export interface FiltroHistorico {
  tipo?: string;
  de?: string;
  ate?: string;
  q?: string;
  pagina?: number;
  por_pagina?: number;
}

export const TIPOS_HISTORICO: { valor: string; nome: string }[] = [
  { valor: 'NOTA', nome: 'Notas (todas)' },
  { valor: 'NOTA_CONCLUIDA', nome: 'Nota concluída' },
  { valor: 'NOTA_REJEITADA', nome: 'Nota rejeitada' },
  { valor: 'CADASTRO_PRODUTO', nome: 'Cadastro de produto' },
  { valor: 'ALTERACAO_PRODUTO', nome: 'Alteração de produto' },
  { valor: 'ALTERACAO_PRECO', nome: 'Alteração de preço' },
  { valor: 'MARGEM_INDIVIDUAL', nome: 'Margem individual' },
  { valor: 'PRECO_TRAVADO', nome: 'Preço travado' },
  { valor: 'ESTOQUE', nome: 'Entrada ou saída de estoque' },
  { valor: 'VENDA', nome: 'Venda' },
  { valor: 'AJUSTE', nome: 'Ajuste' },
  { valor: 'PAGAMENTO', nome: 'Pagamento' },
  { valor: 'LANCAMENTO', nome: 'Lançamento' },
  { valor: 'MANIFESTACAO', nome: 'Manifestação' },
  { valor: 'CONFIGURACAO', nome: 'Alteração de configuração' },
];

@Service()
export class HistoricoService {
  private readonly http = inject(HttpClient);

  listar(filtro: FiltroHistorico): Observable<Pagina<Registro>> {
    return this.http.get<Pagina<Registro>>(`${API_URL}/historico`, { params: semVazios(filtro) });
  }
}

// ---------- Início e sino ----------

/** X2: checklist do primeiro acesso. */
export interface PassosPrimeiroAcesso {
  loja: boolean;
  margem: boolean;
  categorias: boolean;
  nota: boolean;
}

export interface Inicio {
  primeiro_acesso: boolean;
  passos: PassosPrimeiroAcesso;
  nome_usuario: string;
  cartoes: {
    produtos: number;
    notas_novas: number;
    propostas_preco: number;
    baixo_estoque: number;
    etiquetas_pendentes: number;
    manifestacoes_pendentes: number;
    manifestacao_prazo: string | null;
    contas_7_dias: number;
    contas_7_dias_valor: number;
    contas_atrasadas: number;
  };
  ultima_nota: NotaLinha | null;
  importada_por: string | null;
  outras_pendentes: number;
  margem: { percentual: number; arredondar: boolean; exemplo_custo: number; exemplo_calculado: number; exemplo_final: number };
  atencao_estoque: { id: number; nome: string; unidade_venda: string; estoque_atual: number; estoque_minimo: number }[];
  atividade: Registro[];
}

export interface Aviso {
  tipo: string;
  titulo: string;
  texto: string;
  link: string;
  quantidade: number;
  em: string | null;
  nivel: 'info' | 'aviso' | 'erro';
  lido: boolean;
}

export interface Avisos {
  nao_lidos: number;
  itens: Aviso[];
}

@Service()
export class InicioService {
  private readonly http = inject(HttpClient);

  inicio(): Observable<Inicio> {
    return this.http.get<Inicio>(`${API_URL}/inicio`);
  }
  avisos(): Observable<Avisos> {
    return this.http.get<Avisos>(`${API_URL}/avisos`);
  }
  marcarLidos(): Observable<Avisos> {
    return this.http.post<Avisos>(`${API_URL}/avisos/lidos`, {});
  }
}
