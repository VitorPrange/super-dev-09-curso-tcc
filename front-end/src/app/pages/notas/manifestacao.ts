import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { RevisaoService, numeroNota } from '../../core/notas';
import { NOME_EVENTO, SefazService, TipoManifestacao } from '../../core/sefaz';
import { Icon } from '../../shared/icon';

const OPCOES: { valor: TipoManifestacao; nome: string; texto: string }[] = [
  { valor: 'CONFIRMACAO', nome: 'Confirmar operação', texto: 'A operação ocorreu e a mercadoria foi recebida.' },
  { valor: 'DESCONHECIMENTO', nome: 'Não reconheço esta operação', texto: 'Desconhecimento: a loja não fez este pedido.' },
  { valor: 'NAO_REALIZADA', nome: 'Operação não realizada', texto: 'O pedido existiu, mas a operação não aconteceu (ex.: devolvida, cancelada).' },
];

/** N10 — Manifestação final. `estado`: 'lista' (pendentes) | 'nota' / 'confirmar' (registrar para a nota `id`). */
@Component({
  selector: 'app-manifestacao',
  imports: [RouterLink, Icon, DatePipe],
  template: `
<div class="page">
  @if (estado() === 'lista') {
    <div class="page-head">
      <div class="grow"><h1>Manifestações pendentes</h1><p>Notas em que a ciência já foi dada. Registre a manifestação final antes do prazo.</p></div>
      <a class="btn" routerLink="/notas"><app-icon name="arrow-left" />Notas fiscais</a>
    </div>
    <div class="alert warn"><app-icon name="alert" /><span>Prazo usado como alerta: <span class="strong">90 dias após a autorização</span> (o menor valor encontrado; as fontes divergem, não verificado). Combine com o contador antes de usar de verdade.</span></div>
    <div class="card">
      <table class="table">
        <thead><tr><th>Nota</th><th>Fornecedor</th><th class="r">Valor</th><th>Ciência dada em</th><th>Prazo de alerta</th><th class="r"><span class="sr-only">Ações</span></th></tr></thead>
        <tbody>
          @for (p of pendentes.value() ?? []; track p.nota_id) {
            <tr><td class="strong"><a [routerLink]="['/notas', p.nota_id]">NF-e {{ numeroNota(p.numero) }}</a></td><td>{{ p.fornecedor ?? '—' }}</td><td class="r">{{ reais(p.valor_total) }}</td>
              <td>{{ p.ciencia_em | date: 'dd/MM/yyyy' }}</td>
              <td>@if (p.prazo) { <span class="badge" [class.red]="(p.dias_restantes ?? 99) <= 7" [class.amb]="(p.dias_restantes ?? 99) > 7 && (p.dias_restantes ?? 99) <= 30">{{ p.prazo | date: 'dd/MM/yyyy' }} · {{ p.dias_restantes }} dias</span> } @else { — }</td>
              <td class="r"><a class="btn sm" [class.primary]="(p.dias_restantes ?? 99) <= 7" [routerLink]="['/notas', p.nota_id, 'manifestacao']">Manifestar</a></td></tr>
          } @empty {
            @if (!pendentes.isLoading()) { <tr><td colspan="6"><div class="empty"><span class="ico"><app-icon name="check-circle" [size]="30" /></span><h3>Nenhuma manifestação pendente</h3></div></td></tr> } @else { <tr><td colspan="6" class="mut">Carregando…</td></tr> }
          }
        </tbody>
      </table>
      <div class="row small mut g16"><span class="row g6"><span class="dot"></span>acima de 30 dias</span><span class="row g6"><span class="dot amb"></span>8 a 30 dias</span><span class="row g6"><span class="dot red"></span>até 7 dias</span></div>
    </div>
  } @else {
    @if (nota.value(); as n) {
      <div class="page-head">
        <div class="grow"><h1>Manifestação final</h1><p>NF-e {{ numeroNota(n.numero) }} · {{ n.fornecedor_nome ?? '—' }} · {{ reais(n.valor_total) }}@if (prazo(); as pz) { · prazo de alerta {{ pz | date: 'dd/MM/yyyy' }} }</p></div>
        <a class="btn" routerLink="/notas/manifestacoes"><app-icon name="arrow-left" />Manifestações pendentes</a>
      </div>
      @if (jaFinal()) {
        <div class="alert ok" role="status"><app-icon name="check-circle" /><span>Esta nota já tem manifestação final. Veja o registro ao lado.</span></div>
      }
      <div class="split">
        <div class="card p24" role="radiogroup" aria-labelledby="titulo-manif">
          <h2 id="titulo-manif">O que aconteceu com esta operação?</h2>
          @for (o of opcoes; track o.valor) {
            <button type="button" class="option" role="radio" [class.on]="escolha() === o.valor" [attr.aria-checked]="escolha() === o.valor" [disabled]="jaFinal()" (click)="escolha.set(o.valor)">
              <span class="radio" [class.on]="escolha() === o.valor"></span>
              <span class="col g4" style="text-align:left"><span class="strong">{{ o.nome }}</span><span class="small mut">{{ o.texto }}</span></span>
            </button>
          }
          @if (escolha() === 'NAO_REALIZADA') {
            <div class="field"><label for="just">Justificativa (obrigatória)</label>
              <textarea id="just" class="input" maxlength="255" placeholder="Explique o motivo" [value]="justificativa()" (input)="justificativa.set($any($event.target).value)"></textarea>
              <span class="hint">De 15 a 255 caracteres ({{ justificativa().trim().length }} agora).</span></div>
          }
          <div class="alert"><app-icon name="info" /><span>Esta manifestação é registrada na SEFAZ e o fornecedor pode vê-la.</span></div>
          @if (erro()) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ erro() }}</span></div> }
          <div class="row end"><a class="btn" routerLink="/notas/manifestacoes">Cancelar</a>
            <button type="button" class="btn primary" [disabled]="!podeRegistrar()" (click)="confirmando.set(true)">Registrar manifestação</button></div>
        </div>
        <div class="card">
          <h3>Situação da nota</h3>
          <div class="timeline">
            <div><span class="tdot" [class.off]="!n.autorizada_em"></span><div><div>Autorizada</div><div class="small mut">{{ (n.autorizada_em | date: 'dd/MM/yyyy') ?? '—' }}</div></div></div>
            @for (ev of eventos.value() ?? []; track ev.id) {
              <div><span class="tdot"></span><div><div>{{ nomeEvento[ev.tipo] }}</div>
                <div class="small mut">{{ ev.criado_em | date: 'dd/MM/yyyy' }}{{ ev.automatico ? ' · automática' : ' · manual' }}</div>
                @switch (ev.situacao) {
                  @case ('PENDENTE_ENVIO') { <div class="small amb">Ainda não chegou ao governo{{ ev.motivo ? ': ' + ev.motivo : '' }}</div> }
                  @case ('REGISTRADO') { <div class="small acc">Aceita pelo governo{{ ev.protocolo ? ' · protocolo ' + ev.protocolo : '' }}</div> }
                  @case ('REJEITADO') { <div class="small red">Recusada pelo governo: {{ ev.motivo }}</div> }
                }
                @if (ev.justificativa) { <div class="small mut">"{{ ev.justificativa }}"</div> }</div></div>
            }
            @if (!jaFinal()) { <div><span class="tdot off"></span><div><div class="amb">Manifestação final</div><div class="small mut">{{ prazo() ? 'alerta em ' + (prazo() | date: 'dd/MM/yyyy') : 'pendente' }}</div></div></div> }
          </div>
          <p class="small mut">Antes de usar em produção: combinar com o contador (D16).</p>
        </div>
      </div>
    } @else if (nota.error()) {
      <div class="empty"><h3>Nota não encontrada</h3><a class="btn" routerLink="/notas">Voltar às notas</a></div>
    }
  }
</div>
@if (confirmando() && nota.value(); as n) {
  <div class="overlay"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="titulo-conf-manif">
    <div class="modal-head"><div class="grow"><h2 id="titulo-conf-manif">Registrar "{{ nomeEscolha() }}"?</h2><p>NF-e {{ numeroNota(n.numero) }} · {{ n.fornecedor_nome ?? '' }}</p></div>
      <button type="button" class="icon-btn" aria-label="Fechar" (click)="confirmando.set(false)"><app-icon name="x" /></button></div>
    <p>O evento é enviado à SEFAZ assinado com o certificado da loja, e o fornecedor pode vê-lo. Depois de registrada, a manifestação final não pode ser trocada por aqui.</p>
    <div class="modal-foot"><button type="button" class="btn" (click)="confirmando.set(false)">Cancelar</button>
      <button type="button" class="btn primary" [disabled]="enviando()" (click)="registrar()">Registrar</button></div>
  </div></div>
}`,
})
export class Manifestacao {
  private readonly sefaz = inject(SefazService);
  private readonly revisao = inject(RevisaoService);
  private readonly router = inject(Router);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEvento = NOME_EVENTO;
  protected readonly opcoes = OPCOES;

  readonly estado = input<string>();
  readonly id = input<string>();
  private readonly notaId = computed(() => (this.estado() === 'lista' ? undefined : Number(this.id()) || undefined));

  readonly pendentes = rxResource({
    params: () => (this.estado() === 'lista' ? true : undefined),
    stream: () => this.sefaz.pendentes(),
  });
  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.revisao.nota(params) });
  readonly eventos = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.sefaz.eventos(params) });

  readonly escolha = signal<TipoManifestacao>('CONFIRMACAO');
  readonly justificativa = signal('');
  readonly confirmando = signal(false);
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);

  readonly jaFinal = computed(() => ['CONFIRMADA', 'DESCONHECIDA', 'NAO_REALIZADA'].includes(this.nota.value()?.manifestacao ?? ''));
  readonly prazo = computed(() => {
    const n = this.nota.value();
    const base = n?.autorizada_em ?? n?.emitida_em;
    if (!base) return null;
    const d = new Date(base);
    d.setDate(d.getDate() + 90); // PLACEHOLDER: o mesmo prazo do back (PRAZO_MANIFESTACAO)
    return d;
  });
  readonly nomeEscolha = computed(() => OPCOES.find((o) => o.valor === this.escolha())?.nome ?? '');
  readonly podeRegistrar = computed(
    () => !this.jaFinal() && (this.escolha() !== 'NAO_REALIZADA' || this.justificativa().trim().length >= 15),
  );

  registrar(): void {
    const id = this.notaId();
    if (!id) return;
    this.enviando.set(true);
    this.erro.set(null);
    const just = this.escolha() === 'NAO_REALIZADA' ? this.justificativa().trim() : null;
    this.sefaz.manifestar(id, this.escolha(), just).subscribe({
      next: () => {
        this.enviando.set(false);
        this.confirmando.set(false);
        this.router.navigate(['/notas/manifestacoes']);
      },
      error: (e) => {
        this.enviando.set(false);
        this.confirmando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
