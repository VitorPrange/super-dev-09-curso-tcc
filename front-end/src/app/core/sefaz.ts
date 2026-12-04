import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';

export type Selo = 'CONECTADO' | 'AGUARDANDO' | 'SEM_CERTIFICADO' | 'CERTIFICADO_INVALIDO' | 'SEM_CONEXAO' | 'MANUAL';
export type ModoCiencia = 'MANUAL' | 'AUTOMATICA';
export type TipoManifestacao = 'CONFIRMACAO' | 'DESCONHECIMENTO' | 'NAO_REALIZADA';

export interface StatusSefaz {
  selo: Selo;
  selo_texto: string;
  ambiente: 'HOMOLOGACAO' | 'PRODUCAO';
  certificado: boolean;
  certificado_titular: string | null;
  certificado_cnpj: string | null;
  certificado_validade: string | null;
  cnpj_loja: string | null;
  ultima_consulta_em: string | null;
  ultimo_resultado: string | null;
  ultimos_documentos: number;
  proxima_consulta_em: string | null;
  pode_buscar: boolean;
  motivo_espera: string | null;
  erro_conexao: string | null;
  ult_nsu: string;
  modo_ciencia: ModoCiencia;
  dias_lembrete_manifestacao: number;
  eventos_pendentes_envio: number;
}

export interface EventoNota {
  id: number;
  tipo: '210210' | '210200' | '210220' | '210240';
  justificativa: string | null;
  automatico: boolean;
  situacao: 'PENDENTE_ENVIO' | 'REGISTRADO' | 'REJEITADO';
  motivo: string | null;
  protocolo: string | null;
  criado_em: string;
}

export const NOME_EVENTO: Record<EventoNota['tipo'], string> = {
  '210210': 'Ciência da operação',
  '210200': 'Confirmação da operação',
  '210220': 'Desconhecimento da operação',
  '210240': 'Operação não realizada',
};

export interface Pendente {
  nota_id: number;
  numero: string | null;
  fornecedor: string | null;
  valor_total: number | null;
  autorizada_em: string | null;
  ciencia_em: string | null;
  prazo: string | null;
  dias_restantes: number | null;
}

/** Classe do selo X5 conforme a situação. */
export function classeSelo(s: Selo): string {
  return { CONECTADO: '', AGUARDANDO: 'neu', SEM_CERTIFICADO: 'blu', MANUAL: 'blu', CERTIFICADO_INVALIDO: 'red', SEM_CONEXAO: 'amb' }[s];
}

@Service()
export class SefazService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/sefaz`;

  status(): Observable<StatusSefaz> {
    return this.http.get<StatusSefaz>(`${this.url}/status`);
  }
  enviarCertificado(arquivo: File, senha: string): Observable<StatusSefaz> {
    const corpo = new FormData();
    corpo.append('arquivo', arquivo);
    corpo.append('senha', senha);
    return this.http.post<StatusSefaz>(`${this.url}/certificado`, corpo);
  }
  buscar(): Observable<{ cstat: string; mensagem: string; novas: number; completadas: number; notas: number[] }> {
    return this.http.post<{ cstat: string; mensagem: string; novas: number; completadas: number; notas: number[] }>(`${this.url}/buscar`, {});
  }
  salvarConfig(c: { modo_ciencia: ModoCiencia; dias_lembrete_manifestacao: number }): Observable<StatusSefaz> {
    return this.http.put<StatusSefaz>(`${this.url}/config`, c);
  }
  ciencia(notaId: number): Observable<EventoNota> {
    return this.http.post<EventoNota>(`${this.url}/notas/${notaId}/ciencia`, {});
  }
  manifestar(notaId: number, tipo: TipoManifestacao, justificativa: string | null): Observable<EventoNota> {
    return this.http.post<EventoNota>(`${this.url}/notas/${notaId}/manifestacao`, { tipo, justificativa });
  }
  /** Manda de novo a ciência e as manifestações que ainda não chegaram ao governo. */
  enviarPendentes(): Observable<{ registrados: number; pendentes: number }> {
    return this.http.post<{ registrados: number; pendentes: number }>(`${this.url}/eventos/enviar`, {});
  }
  eventos(notaId: number): Observable<EventoNota[]> {
    return this.http.get<EventoNota[]>(`${this.url}/notas/${notaId}/eventos`);
  }
  pendentes(): Observable<Pendente[]> {
    return this.http.get<Pendente[]>(`${this.url}/manifestacoes/pendentes`);
  }
}
