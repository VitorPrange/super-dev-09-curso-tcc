import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { NotasService, ResultadoImportacao } from '../../core/notas';
import { Icon } from '../../shared/icon';

/** N5 — Importar XML manualmente (fonte real de dados no TCC 1). */
@Component({
  selector: 'app-importar',
  imports: [RouterLink, Icon],
  template: `
<div class="page">
  <div class="page-head">
    <div class="grow"><h1>Importar XML</h1><p>Envie os arquivos XML das notas de entrada. Eles entram como "Aguardando aprovação".</p></div>
    <a class="btn" routerLink="/notas"><app-icon name="arrow-left" />Notas fiscais</a>
  </div>

  <div class="split">
    <div class="col g20">
      <div class="card p24">
        <div class="drop" [class.over]="arrastando()" (dragover)="$event.preventDefault(); arrastando.set(true)" (dragleave)="arrastando.set(false)" (drop)="soltar($event)">
          <span class="ico"><app-icon name="upload" [size]="30" /></span>
          <h3>Arraste os arquivos .xml para cá</h3>
          <p class="mut">ou</p>
          <label class="btn primary"><app-icon name="files" />Escolher arquivos
            <input class="sr-only" type="file" accept=".xml,text/xml,application/xml" multiple (change)="escolher($event)" />
          </label>
          <p class="small mut">Aceita vários arquivos de uma vez · somente .xml de NF-e · até 5 MB cada</p>
        </div>
      </div>

      @if (arquivos().length || resultados().length) {
      <div class="card">
        @if (!resultados().length) {
          <div class="row sb"><h2>{{ arquivos().length }} {{ arquivos().length === 1 ? 'arquivo selecionado' : 'arquivos selecionados' }}</h2></div>
          <table class="table">
            <thead><tr><th>Arquivo</th><th>Tamanho</th><th class="r"><span class="sr-only">Remover</span></th></tr></thead>
            <tbody>
              @for (a of arquivos(); track $index) {
                <tr><td><div class="row g8"><app-icon name="file" class="acc" />{{ a.name }}</div></td><td class="mut">{{ (a.size / 1024).toFixed(1) }} KB</td>
                <td class="r"><button type="button" class="icon-btn" [attr.aria-label]="'Remover ' + a.name" (click)="remover($index)"><app-icon name="x" [size]="16" /></button></td></tr>
              }
            </tbody>
          </table>
          @if (erro(); as msg) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ msg }}</span></div> }
          <div class="row sb">
            <span class="small mut">Duplicadas e arquivos com erro ficam registrados como "Com erro".</span>
            <div class="row"><button type="button" class="btn" (click)="limpar()">Limpar lista</button>
            <button type="button" class="btn primary" (click)="enviar()" [disabled]="enviando()">{{ enviando() ? 'Importando…' : 'Importar ' + arquivos().length + (arquivos().length === 1 ? ' arquivo' : ' arquivos') }}</button></div>
          </div>
        } @else {
          <div class="row sb"><h2>Resultado da importação</h2><span class="small mut">{{ contar('PRONTA') }} prontas · {{ contar('DUPLICADA') }} duplicadas · {{ contar('ERRO') }} com erro</span></div>
          <table class="table">
            <thead><tr><th>Arquivo</th><th>Situação</th><th class="r"></th></tr></thead>
            <tbody>
              @for (r of resultados(); track $index) {
                <tr [class.hl]="r.status === 'DUPLICADA'">
                  <td><div class="row g8"><app-icon name="file" [class]="r.status === 'PRONTA' ? 'acc' : r.status === 'ERRO' ? 'red' : 'amb'" />{{ r.arquivo }}</div>
                    @if (r.aviso) { <div class="small amb">{{ r.aviso }}</div> }</td>
                  <td><span class="badge" [class.amb]="r.status === 'DUPLICADA'" [class.red]="r.status === 'ERRO'">{{ r.status === 'PRONTA' ? 'Pronta' : r.mensagem }}</span></td>
                  <td class="r">
                    @if (r.status === 'PRONTA') { <a class="small acc" [routerLink]="['/notas', r.nota_id, 'itens']">Analisar</a> }
                    @if (r.duplicada_de_id) { <a class="small acc" [routerLink]="['/notas', r.duplicada_de_id]">Ver nota</a> }
                  </td>
                </tr>
              }
            </tbody>
          </table>
          <div class="row sb"><span></span><div class="row"><button type="button" class="btn" (click)="limpar()">Importar mais</button><a class="btn primary" routerLink="/notas">Ver notas fiscais</a></div></div>
        }
      </div>
      }
    </div>

    <div class="col g20">
      <div class="card">
        <h3>O que é verificado</h3>
        @for (v of verificacoes; track v) { <div class="row top small"><app-icon name="check" class="acc" [size]="16" /><span>{{ v }}</span></div> }
      </div>
      <div class="card info">
        <div class="row g8 strong"><app-icon name="info" />Notas importadas à mão</div>
        <p class="small">Entram com o XML completo: não passam pela ciência nem pela manifestação na SEFAZ.</p>
      </div>
    </div>
  </div>
</div>`,
  styles: `.drop { border: 2px dashed var(--line-strong); border-radius: var(--r-card); background: var(--tint); padding: 40px; display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center; } .drop.over { border-color: var(--accent); background: var(--accent-soft); } .drop .ico { width: 64px; height: 64px; border-radius: var(--r-card); background: var(--accent-soft); color: var(--accent); display: flex; align-items: center; justify-content: center; }`,
})
export class Importar {
  private readonly api = inject(NotasService);

  readonly arquivos = signal<File[]>([]);
  readonly resultados = signal<ResultadoImportacao[]>([]);
  readonly arrastando = signal(false);
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);

  private adicionar(lista: FileList | null | undefined): void {
    if (!lista) return;
    this.resultados.set([]);
    this.arquivos.update((atuais) => [...atuais, ...Array.from(lista)]);
  }
  escolher(evento: Event): void {
    const input = evento.target as HTMLInputElement;
    this.adicionar(input.files);
    input.value = '';
  }
  soltar(evento: DragEvent): void {
    evento.preventDefault();
    this.arrastando.set(false);
    this.adicionar(evento.dataTransfer?.files);
  }
  remover(i: number): void {
    this.arquivos.update((a) => a.filter((_, j) => j !== i));
  }
  limpar(): void {
    this.arquivos.set([]);
    this.resultados.set([]);
    this.erro.set(null);
  }
  contar(status: ResultadoImportacao['status']): number {
    return this.resultados().filter((r) => r.status === status).length;
  }
  enviar(): void {
    this.enviando.set(true);
    this.erro.set(null);
    this.api.importar(this.arquivos()).subscribe({
      next: (r) => {
        this.resultados.set(r);
        this.arquivos.set([]);
        this.enviando.set(false);
      },
      error: (e) => {
        this.erro.set(mensagemDeErro(e));
        this.enviando.set(false);
      },
    });
  }

  readonly verificacoes = [
    'O arquivo é um XML bem formado',
    'A estrutura é de uma NF-e',
    'A chave de acesso tem 44 dígitos',
    'A chave ainda não foi importada',
    'O destinatário é a loja (aviso)',
  ];
}
