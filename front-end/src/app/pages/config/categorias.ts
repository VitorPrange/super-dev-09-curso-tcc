import { HttpClient } from '@angular/common/http';
import { Component, ElementRef, effect, inject, signal, viewChild } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { API_URL, mensagemDeErro } from '../../core/api';
import { Categoria } from '../../core/produtos';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

/** C3 — Categorias. Categoria com produtos não é excluída (mover antes ou desativar). */
@Component({
  selector: 'app-cfg-categorias',
  imports: [Icon, ConfigNav],
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Categorias</h1><p>Os grupos que organizam o catálogo de produtos.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <div class="row sb"><h2>Categorias</h2>
          @if (!criando()) { <button type="button" class="btn sm primary" (click)="abrirNova()"><app-icon name="plus" [size]="15" />Nova categoria</button> }</div>
        @if (criando()) {
          <form class="row" (submit)="$event.preventDefault(); criar(novo)">
            <label class="input focus grow"><span class="sr-only">Nome da nova categoria</span><input #novo maxlength="60" placeholder="Ex.: JARDINAGEM" style="text-transform:uppercase" /></label>
            <button type="submit" class="btn primary sm">Criar</button><button type="button" class="btn sm ghost" (click)="criando.set(false)">Cancelar</button>
          </form>
        }
        <table class="table">
          <thead><tr><th>Nome</th><th class="r">Produtos</th><th>Situação</th><th class="r"><span class="sr-only">Ações</span></th></tr></thead>
          <tbody>
            @for (c of lista.value() ?? []; track c.id) {
              <tr [class.muted]="!c.ativa">
                <td class="strong">
                  @if (renomeando() === c.id) {
                    <form class="row g8" (submit)="$event.preventDefault(); renomear(c, nome.value)">
                      <label class="input grow"><span class="sr-only">Novo nome</span><input #nome maxlength="60" [value]="c.nome" style="text-transform:uppercase" /></label>
                      <button type="submit" class="btn xs primary">Salvar</button><button type="button" class="btn xs" (click)="renomeando.set(null)">Cancelar</button></form>
                  } @else { {{ c.nome }} }
                </td>
                <td class="r">{{ c.qtd_produtos }}</td>
                <td><span class="badge" [class.neu]="!c.ativa">{{ c.ativa ? 'Ativa' : 'Desativada' }}</span></td>
                <td class="r">
                  <button type="button" class="small acc link" (click)="renomeando.set(c.id)">Renomear</button> ·
                  <button type="button" class="small link" (click)="alternar(c)">{{ c.ativa ? 'Desativar' : 'Reativar' }}</button>
                  @if (!c.qtd_produtos) { · <button type="button" class="small red link" (click)="excluir(c)">Excluir</button> }
                </td>
              </tr>
            } @empty {
              @if (!lista.isLoading()) { <tr><td colspan="4" class="mut">Nenhuma categoria ainda.</td></tr> } @else { <tr><td colspan="4" class="mut">Carregando…</td></tr> }
            }
          </tbody>
        </table>
        <div class="alert"><app-icon name="info" /><span>Uma categoria com produtos não pode ser excluída: mova os produtos antes ou apenas desative.</span></div>
      </div>
    </div>
  </div>
</div>`,
})
export class CfgCategorias {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/categorias`;

  readonly lista = rxResource({ stream: () => this.http.get<Categoria[]>(this.url, { params: { incluir_inativas: true } }) });
  readonly criando = signal(false);
  readonly renomeando = signal<number | null>(null);
  readonly erro = signal<string | null>(null);
  private readonly campoNovo = viewChild<ElementRef<HTMLInputElement>>('novo');
  private readonly campoNome = viewChild<ElementRef<HTMLInputElement>>('nome');

  constructor() {
    // Ao abrir "Nova categoria" ou "Renomear", o cursor já vai para o campo do nome.
    effect(() => this.campoNovo()?.nativeElement.focus());
    effect(() => {
      const c = this.campoNome()?.nativeElement;
      c?.focus();
      c?.select();
    });
  }

  abrirNova(): void {
    this.renomeando.set(null);
    this.criando.set(true);
  }

  criar(campo: HTMLInputElement): void {
    const nome = campo.value.trim();
    if (!nome) return;
    this.http.post<Categoria>(this.url, { nome }).subscribe({
      next: () => {
        campo.value = '';
        this.criando.set(false);
        this.depois();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  renomear(c: Categoria, nome: string): void {
    if (!nome.trim() || nome.trim().toUpperCase() === c.nome) {
      this.renomeando.set(null);
      return;
    }
    this.http.put<Categoria>(`${this.url}/${c.id}`, { nome: nome.trim() }).subscribe({
      next: () => {
        this.renomeando.set(null);
        this.depois();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  alternar(c: Categoria): void {
    this.http.put<Categoria>(`${this.url}/${c.id}`, { ativa: !c.ativa }).subscribe({
      next: () => this.depois(),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  excluir(c: Categoria): void {
    this.http.delete<void>(`${this.url}/${c.id}`).subscribe({
      next: () => this.depois(),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  private depois(): void {
    this.erro.set(null);
    this.lista.reload();
  }
}
