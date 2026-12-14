import { HttpClient } from '@angular/common/http';
import { DestroyRef, DOCUMENT, Service, computed, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { API_URL, mensagemDeErro } from './api';

export type FaseAtualizacao = 'parado' | 'baixando' | 'permissao' | 'instalando';

export interface Sistema {
  instalado: boolean;
  versao: string;
  atualizacao: {
    nova_versao: string | null;
    novidades: string | null;
    tamanho: number | null;
    verificado_em: string | null;
    fase: FaseAtualizacao;
    progresso: number;
    erro: string | null;
    ultimo_resultado: { ok: boolean; versao: string; mensagem: string } | null;
  };
  backup: { pasta: string; quantidade: number; ultimo_em: string | null; erro: string | null };
}

export interface Saude {
  app: string;
  versao: string;
  nova_versao: string | null;
}

const OCIOSO = 10 * 60_000;
const ATUALIZANDO = 2_000;
const DEMOROU = 15 * 60_000;

/**
 * Versão do Pet Agro instalado e atualização.
 *
 * Com a tela parada, pergunta só ao /health, que não pede login: uma sessão vencida não pode tirar a pessoa do meio de
 * uma venda. Quando a versão do servidor muda, recarrega a página, porque a tela aberta é da versão antiga.
 */
@Service()
export class SistemaService {
  private readonly http = inject(HttpClient);
  private readonly janela = inject(DOCUMENT).defaultView;
  private readonly url = `${API_URL}/sistema`;
  private relogio: ReturnType<typeof setTimeout> | undefined;
  private versaoDaTela: string | null = null;
  private comecou = 0;

  readonly novaVersao = signal<string | null>(null);
  readonly atualizando = signal(false);
  readonly fase = signal<FaseAtualizacao>('parado');
  readonly progresso = signal(0);
  readonly erro = signal<string | null>(null);
  readonly demorou = signal(false);

  readonly andamento = computed(() => {
    if (this.demorou()) return 'Está demorando mais que o normal. Feche esta janela e abra o Pet Agro pelo ícone da área de trabalho.';
    switch (this.fase()) {
      case 'baixando': return `Baixando a versão nova: ${this.progresso()}%`;
      case 'permissao': return 'Clique em "Sim" na permissão do Windows. Se ela não apareceu, procure um escudo piscando na barra de baixo.';
      default: return 'Instalando. O Pet Agro volta sozinho em alguns minutos; não desligue o computador.';
    }
  });

  constructor() {
    this.consultar();
    inject(DestroyRef).onDestroy(() => clearTimeout(this.relogio));
  }

  ver(): Observable<Sistema> {
    return this.http.get<Sistema>(this.url).pipe(tap((s) => this.novaVersao.set(s.atualizacao.nova_versao)));
  }

  verificar(): Observable<Sistema> {
    return this.http.post<Sistema>(`${this.url}/verificar`, {}).pipe(tap((s) => this.novaVersao.set(s.atualizacao.nova_versao)));
  }

  fazerBackup(): Observable<Sistema> {
    return this.http.post<Sistema>(`${this.url}/backup`, {});
  }

  atualizar(): void {
    if (this.atualizando()) return;
    this.erro.set(null);
    this.demorou.set(false);
    this.progresso.set(0);
    this.fase.set('baixando');
    this.atualizando.set(true);
    this.comecou = Date.now();
    this.http.post<Sistema>(`${this.url}/atualizar`, {}).subscribe({
      next: () => this.agendar(ATUALIZANDO),
      error: (e) => this.parar(mensagemDeErro(e)),
    });
  }

  private agendar(ms: number): void {
    clearTimeout(this.relogio);
    this.relogio = setTimeout(() => this.consultar(), ms);
  }

  private consultar(): void {
    this.http.get<Saude>(`${API_URL}/health`).subscribe({
      next: (s) => {
        if (s.app !== 'pam-agro') return this.semResposta();
        this.versaoDaTela ??= s.versao;
        if (s.versao !== this.versaoDaTela) {
          this.janela?.location.reload();
          return;
        }
        this.novaVersao.set(s.nova_versao);
        if (this.atualizando()) this.acompanhar();
        else this.agendar(OCIOSO);
      },
      error: () => this.semResposta(),
    });
  }

  private acompanhar(): void {
    this.http.get<Sistema>(this.url).subscribe({
      next: ({ atualizacao: a }) => {
        // O servidor voltou com a mesma versão: o instalador desistiu e deixou o motivo.
        if (a.fase === 'parado') {
          this.parar(a.erro ?? (a.ultimo_resultado?.ok === false ? a.ultimo_resultado.mensagem : 'A atualização não foi feita. Tente de novo.'));
          return;
        }
        this.fase.set(a.fase);
        this.progresso.set(a.progresso);
        this.agendar(ATUALIZANDO);
      },
      error: () => this.semResposta(),
    });
  }

  /** Durante a atualização é o esperado: o servidor está sendo trocado. */
  private semResposta(): void {
    if (this.atualizando()) {
      this.fase.set('instalando');
      if (Date.now() - this.comecou > DEMOROU) this.demorou.set(true);
    }
    this.agendar(this.atualizando() ? ATUALIZANDO : OCIOSO);
  }

  private parar(erro: string): void {
    this.atualizando.set(false);
    this.fase.set('parado');
    this.erro.set(erro);
    this.agendar(OCIOSO);
  }
}
