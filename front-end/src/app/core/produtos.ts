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
export function semVazios(filtro: object): Record<string, string | number | boolean> {
  return Object.fromEntries(
    Object.entries(filtro).filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false),
  );
}

@Service()
export class ProdutosService {
  private readonly http = inject(HttpClient);

  listar(filtro: FiltroProdutos): Observable<Pagina<ProdutoLinha>> {
    return this.http.get<Pagina<ProdutoLinha>>(`${API_URL}/produtos`, { params: semVazios(filtro) });
  }

  desativar(id: number): Observable<ProdutoLinha> {
    return this.http.post<ProdutoLinha>(`${API_URL}/produtos/${id}/desativar`, {});
  }

  reativar(id: number): Observable<ProdutoLinha> {
    return this.http.post<ProdutoLinha>(`${API_URL}/produtos/${id}/reativar`, {});
  }

  codigoInterno(): Observable<{ codigo_barras: string }> {
    return this.http.post<{ codigo_barras: string }>(`${API_URL}/produtos/codigo-interno`, {});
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
