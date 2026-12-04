import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { EstadoNota, FiltroNotas, NOME_ESTADO, NotaLinha, NotasService, numeroNota } from '../../core/notas';
import { SefazService } from '../../core/sefaz';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { Data } from '../../shared/data';
import { Total } from '../../shared/total';

type Chip = EstadoNota | 'TODAS' | 'PENDENTES' | 'MANIFESTACAO';

/**
 * Notas fiscais (antiga "Notificações"), com dados da API.
 * "Buscar notas agora" e a ciência (N1) usam a SEFAZ em homologação (encontro 10).
 */
@Component({
  selector: 'app-notas',
  imports: [RouterLink, Icon, DatePipe, Total, Escolha, Opcao, Data],
  templateUrl: './notas.html',
})
export class Notas {
  private readonly api = inject(NotasService);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;

  readonly estado = input<string>();

  /** Filtros que chegam pela URL (links do Início e do sino): ?pendentes=true, ?estado=APLICADA… */
  readonly pendentes = input<string>();
  readonly manifestacao_pendente = input<string>();
  readonly chipEscolhido = signal<Chip | null>(null);
  readonly chip = computed<Chip>(() => {
    const escolhido = this.chipEscolhido();
    if (escolhido) return escolhido;
    if (this.pendentes() === 'true') return 'PENDENTES';
    if (this.manifestacao_pendente() === 'true') return 'MANIFESTACAO';
    const e = this.estado();
    return e && e in NOME_ESTADO ? (e as EstadoNota) : 'TODAS';
  });
  /** Aviso vindo de outra tela (ex.: "Rascunho salvo", N7). */
  readonly aviso = signal<string | null>((inject(Router).currentNavigation()?.extras.state?.['aviso'] as string | undefined) ?? null);
  readonly busca = signal('');
  readonly de = signal('');
  readonly ate = signal('');
  readonly pagina = signal(1);
  readonly porPagina = 25;

  readonly chips: { valor: Chip; nome: string }[] = [
    { valor: 'TODAS', nome: 'Todas' },
    { valor: 'PENDENTES', nome: 'Pendentes' },
    { valor: 'AGUARDANDO_CIENCIA', nome: 'Aguardando ciência' },
    { valor: 'AGUARDANDO_APROVACAO', nome: 'Aguardando aprovação' },
    { valor: 'RASCUNHO', nome: 'Rascunho' },
    { valor: 'APLICADA', nome: 'Etiquetas pendentes' },
    { valor: 'MANIFESTACAO', nome: 'Manifestação pendente' },
    { valor: 'CONCLUIDA', nome: 'Concluídas' },
    { valor: 'REJEITADA', nome: 'Rejeitadas' },
    // "Com erro" saiu: XML com problema ou repetido só avisa na tela de importação, não vira nota.
  ];

  private readonly filtro = computed<FiltroNotas>(() => {
    const c = this.chip();
    return {
      estado: c === 'TODAS' || c === 'MANIFESTACAO' || c === 'PENDENTES' ? undefined : c,
      pendentes: c === 'PENDENTES',
      manifestacao_pendente: c === 'MANIFESTACAO',
      q: this.busca().trim(),
      de: this.de(),
      ate: this.ate(),
      pagina: this.pagina(),
      por_pagina: this.porPagina,
    };
  });

  private readonly sefaz = inject(SefazService);
  readonly sefazStatus = rxResource({ stream: () => this.sefaz.status() });
  readonly buscando = signal(false);
  readonly erroBusca = signal<string | null>(null);
  readonly cienciaDe = signal<NotaLinha | null>(null);
  readonly enviandoCiencia = signal(false);
  readonly erroCiencia = signal<string | null>(null);

  readonly notas = rxResource({ params: () => this.filtro(), stream: ({ params }) => this.api.listar(params) });
  readonly resumo = rxResource({ stream: () => this.api.resumo() });
  readonly erro = computed(() => (this.notas.error() ? mensagemDeErro(this.notas.error()) : null));
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.notas.value()?.total ?? 0) / this.porPagina)));
  readonly temFiltro = computed(() => this.chip() !== 'TODAS' || !!this.busca().trim() || !!this.de() || !!this.ate());

  contagem(c: Chip): number | null {
    const r = this.resumo.value();
    if (!r) return null;
    if (c === 'TODAS') return Object.values(r.por_estado).reduce((a, b) => a + b, 0);
    if (c === 'MANIFESTACAO') return r.manifestacao_pendente;
    if (c === 'PENDENTES') return r.pendentes;
    return r.por_estado[c];
  }

  /** Total do topo: filtra pelo chip dele; clicar de novo volta para "Todas". */
  usarTotal(c: Chip): void {
    this.escolher(this.chip() === c ? 'TODAS' : c);
  }

  escolher(c: Chip): void {
    this.chipEscolhido.set(c);
    this.pagina.set(1);
  }
  mudar(sinal: 'busca' | 'de' | 'ate', valor: string): void {
    this[sinal].set(valor);
    this.pagina.set(1);
  }
  limpar(): void {
    this.chipEscolhido.set('TODAS');
    this.busca.set('');
    this.de.set('');
    this.ate.set('');
    this.pagina.set(1);
  }
  irPara(p: number): void {
    if (p >= 1 && p <= this.totalPaginas()) this.pagina.set(p);
  }

  buscarAgora(): void {
    this.buscando.set(true);
    this.erroBusca.set(null);
    this.sefaz.buscar().subscribe({
      next: (r) => {
        this.buscando.set(false);
        this.aviso.set(r.mensagem);
        this.recarregar();
      },
      error: (e) => {
        this.buscando.set(false);
        this.erroBusca.set(mensagemDeErro(e));
        this.sefazStatus.reload();
      },
    });
  }

  darCiencia(n: NotaLinha): void {
    this.enviandoCiencia.set(true);
    this.erroCiencia.set(null);
    this.sefaz.ciencia(n.id).subscribe({
      next: (ev) => {
        this.enviandoCiencia.set(false);
        this.cienciaDe.set(null);
        this.aviso.set(
          ev.situacao === 'REGISTRADO' ? `Ciência aceita pelo governo na NF-e ${numeroNota(n.numero)}. Os itens chegam na próxima busca.`
          : ev.situacao === 'REJEITADO' ? `O governo recusou a ciência da NF-e ${numeroNota(n.numero)}: ${ev.motivo ?? ''}`
          : `Ciência gravada na NF-e ${numeroNota(n.numero)}, mas ainda não chegou ao governo (${ev.motivo ?? 'sem conexão'}). O PAM tenta de novo sozinho.`);
        this.recarregar();
      },
      error: (e) => {
        this.enviandoCiencia.set(false);
        this.erroCiencia.set(mensagemDeErro(e));
      },
    });
  }

  private recarregar(): void {
    this.notas.reload();
    this.resumo.reload();
    this.sefazStatus.reload();
  }

  /** Para onde o botão "Próximo passo" leva, conforme o estado. */
  proximo(n: NotaLinha): { rotulo: string; link: (string | number)[]; primario: boolean } {
    switch (n.estado) {
      case 'AGUARDANDO_APROVACAO':
        return { rotulo: 'Analisar nota', link: ['/notas', n.id, 'itens'], primario: true };
      case 'RASCUNHO':
        return { rotulo: 'Continuar análise', link: ['/notas', n.id, 'decisao'], primario: false };
      case 'APLICADA':
        return { rotulo: 'Atualizar etiquetas', link: ['/notas', n.id, 'etiquetas', 'pendentes'], primario: false };
      case 'COM_ERRO':
        return { rotulo: 'Ver detalhe', link: ['/notas', n.id], primario: false };
      default:
        return { rotulo: 'Ver histórico', link: ['/notas', n.id], primario: false };
    }
  }

  classeEstado(e: EstadoNota): string {
    return { COM_ERRO: 'red', AGUARDANDO_CIENCIA: 'blu', BAIXANDO_ITENS: 'blu', CONCLUIDA: 'neu', REJEITADA: 'neu', APLICADA: '' }[
      e as string
    ] ?? 'amb';
  }
}
