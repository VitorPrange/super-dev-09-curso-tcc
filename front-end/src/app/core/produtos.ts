import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';

export type SituacaoEstoque = 'NORMAL' | 'BAIXO' | 'SEM';

export interface Pagina<T> {
  itens: T[];
  total: number;
  pagina: number;
  por_pagina: number;
}

export interface ProdutoLinha {
  id: number;
  nome: string;
  categoria: { id: number; nome: string };
  unidade_venda: string;
  estoque_atual: number;
  estoque_minimo: number;
  preco_venda: number; // centavos
  ultimo_custo: number | null;
  codigo_barras: string | null;
  atualizado_em: string;
  situacao_estoque: SituacaoEstoque;
  preco_travado: boolean;
  margem_individual: number | null;
  restrita: boolean;
  ativo: boolean;
}

/** Resposta do leitor da venda: `quantidade` é 1, ou o peso quando o código é da etiqueta da balança. */
export interface ProdutoLido extends ProdutoLinha {
  quantidade: number;
}

export interface Categoria {
  id: number;
  nome: string;
  ativa: boolean;
  qtd_produtos: number;
}

export interface FiltroProdutos {
  q?: string;
  categoria_id?: number;
  estoque?: SituacaoEstoque;
  restrita?: boolean;
  travado?: boolean;
  margem_individual?: boolean;
  incluir_inativos?: boolean;
  ordenar?: string;
  pagina?: number;
  por_pagina?: number;
}

/** Tira os filtros vazios antes de virar query string. */
export function semVazios(filtro: object): Record<string, string | number | boolean | readonly string[]> {
  return Object.fromEntries(
    Object.entries(filtro).filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false),
  );
}

export type MarcaRestrita = 'AUTO' | 'RESTRITO' | 'NAO_RESTRITO';

export interface ProdutoDetalheApi extends ProdutoLinha {
  codigo_balanca: number | null;
  ncm: string | null;
  observacoes: string | null;
  restrita_marca: MarcaRestrita;
  restrita_motivo: string | null;
  criado_em: string;
  /** Venda + saída manual + perda nos últimos 30 dias, menos estornos de venda. */
  saidas_30_dias: number;
  movimentos: { id: number; tipo: string; quantidade: number; saldo_apos: number; motivo: string | null; observacao: string | null; nota_id: number | null; venda_id: number | null; em: string }[];
  historico_precos: { id: number; preco_anterior: number | null; preco_novo: number; custo: number | null; margem_usada: string | null; margem_percentual: number | null; origem: 'CADASTRO' | 'MANUAL' | 'NOTA'; nota_id: number | null; usuario_id: number | null; em: string }[];
  fornecedores: { id: number; fornecedor_id: number; fornecedor_nome: string; codigo_fornecedor: string; fator_conversao: number; ultimo_custo: number | null }[];
}

export interface ProdutoGravar {
  nome: string;
  categoria_id: number;
  unidade_venda: string;
  preco_venda: number;
  estoque_minimo: number;
  codigo_barras: string | null;
  codigo_balanca: number | null;
  ncm: string | null;
  restrita_marca: MarcaRestrita;
  preco_travado: boolean;
  margem_individual: number | null;
  observacoes: string | null;
  estoque_inicial?: number;
}

@Service()
export class ProdutosService {
  private readonly http = inject(HttpClient);

  listar(filtro: FiltroProdutos): Observable<Pagina<ProdutoLinha>> {
    return this.http.get<Pagina<ProdutoLinha>>(`${API_URL}/produtos`, { params: semVazios(filtro) });
  }
  /** Planilha com a lista inteira (mesmos filtros da tela). */
  exportar(filtro: FiltroProdutos): Observable<Blob> {
    const { pagina: _p, por_pagina: _pp, ...resto } = filtro;
    return this.http.get(`${API_URL}/produtos/exportar`, { params: semVazios(resto), responseType: 'blob' });
  }

  detalhe(id: number): Observable<ProdutoDetalheApi> {
    return this.http.get<ProdutoDetalheApi>(`${API_URL}/produtos/${id}`);
  }

  criar(p: ProdutoGravar): Observable<ProdutoDetalheApi> {
    return this.http.post<ProdutoDetalheApi>(`${API_URL}/produtos`, p);
  }

  alterar(id: number, p: ProdutoGravar): Observable<ProdutoDetalheApi> {
    return this.http.put<ProdutoDetalheApi>(`${API_URL}/produtos/${id}`, p);
  }

  margemGlobal(): Observable<{ margem_global: number; arredondar_precos: boolean }> {
    return this.http.get<{ margem_global: number; arredondar_precos: boolean }>(`${API_URL}/config/precos`);
  }

  desativar(id: number): Observable<ProdutoLinha> {
    return this.http.post<ProdutoLinha>(`${API_URL}/produtos/${id}/desativar`, {});
  }

  reativar(id: number): Observable<ProdutoLinha> {
    return this.http.post<ProdutoLinha>(`${API_URL}/produtos/${id}/reativar`, {});
  }


  categorias(): Observable<Categoria[]> {
    return this.http.get<Categoria[]>(`${API_URL}/categorias`);
  }
}

/** C2, abas 2 e 3 (também usados pelo menu ⋯ do item da nota). */
@Service()
export class PrecosService {
  private readonly http = inject(HttpClient);

  travar(produtoId: number): Observable<unknown> {
    return this.http.post(`${API_URL}/precos-travados`, { produto_id: produtoId });
  }
  destravar(produtoId: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/precos-travados/${produtoId}`);
  }
  definirMargem(produtoId: number, percentual: number, jaTem: boolean): Observable<unknown> {
    return jaTem
      ? this.http.put(`${API_URL}/margens-individuais/${produtoId}`, { percentual })
      : this.http.post(`${API_URL}/margens-individuais`, { produto_id: produtoId, percentual });
  }
  removerMargem(produtoId: number): Observable<void> {
    return this.http.delete<void>(`${API_URL}/margens-individuais/${produtoId}`);
  }
}

/** Salva um arquivo vindo da API (planilha, XML) no computador. */
export function salvarArquivo(blob: Blob, nome: string): void {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = nome;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function hojeArquivo(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
