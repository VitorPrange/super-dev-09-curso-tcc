import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { Pagina, semVazios } from './produtos';

export type EstadoNota =
  | 'AGUARDANDO_CIENCIA'
  | 'BAIXANDO_ITENS'
  | 'AGUARDANDO_APROVACAO'
  | 'RASCUNHO'
  | 'APLICADA'
  | 'CONCLUIDA'
  | 'REJEITADA'
  | 'COM_ERRO';

export const NOME_ESTADO: Record<EstadoNota, string> = {
  AGUARDANDO_CIENCIA: 'Aguardando ciência',
  BAIXANDO_ITENS: 'Baixando itens',
  AGUARDANDO_APROVACAO: 'Aguardando aprovação',
  RASCUNHO: 'Rascunho',
  APLICADA: 'Etiquetas pendentes',
  CONCLUIDA: 'Concluída',
  REJEITADA: 'Rejeitada',
  COM_ERRO: 'Com erro',
};

export interface NotaLinha {
  id: number;
  chave: string | null;
  numero: string | null;
  serie: string | null;
  fornecedor_id: number | null;
  fornecedor_nome: string | null;
  valor_total: number | null;
  emitida_em: string | null;
  recebida_em: string;
  origem: 'SEFAZ' | 'MANUAL';
  estado: EstadoNota;
  manifestacao: string;
  qtd_itens: number;
  aberta: boolean;
  aviso: string | null;
  erro_codigo: string | null;
  erro_detalhe: string | null;
}

export interface ResumoNotas {
  por_estado: Record<EstadoNota, number>;
  pendentes: number;
  nao_abertas: number;
  manifestacao_pendente: number;
}

export interface ResultadoImportacao {
  arquivo: string;
  status: 'PRONTA' | 'DUPLICADA' | 'ERRO';
  nota_id: number;
  mensagem: string;
  aviso: string | null;
  duplicada_de_id: number | null;
}

export interface FiltroNotas {
  estado?: EstadoNota;
  pendentes?: boolean;
  manifestacao_pendente?: boolean;
  de?: string;
  ate?: string;
  q?: string;
  pagina?: number;
  por_pagina?: number;
}

/** "000.123" a partir do número da nota. */
export function numeroNota(numero: string | null): string {
  if (!numero) return '—';
  return numero.padStart(6, '0').replace(/(\d{3})(\d{3})$/, '$1.$2');
}

@Service()
export class NotasService {
  private readonly http = inject(HttpClient);

  listar(filtro: FiltroNotas): Observable<Pagina<NotaLinha>> {
    return this.http.get<Pagina<NotaLinha>>(`${API_URL}/notas`, { params: semVazios(filtro) });
  }

  resumo(): Observable<ResumoNotas> {
    return this.http.get<ResumoNotas>(`${API_URL}/notas/resumo`);
  }

  importar(arquivos: File[]): Observable<ResultadoImportacao[]> {
    const form = new FormData();
    for (const a of arquivos) form.append('arquivos', a, a.name);
    return this.http.post<ResultadoImportacao[]>(`${API_URL}/notas/importar`, form);
  }

  descartar(id: number): Observable<void> {
    return this.http.post<void>(`${API_URL}/notas/${id}/descartar`, {});
  }
}
