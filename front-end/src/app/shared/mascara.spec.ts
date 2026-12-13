import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CampoMascara } from './mascara';

@Component({
  imports: [CampoMascara],
  template: `
    <input id="valor" mascara="dinheiro" [value]="valor()" (input)="valor.set($any($event.target).value)" />
    <input id="qtd" mascara="quantidade" [numero]="qtd()" (input)="mudar($any($event.target).value)" />`,
})
class Tela {
  readonly valor = signal('');
  readonly qtd = signal(2.5);
  mudar(texto: string): void {
    this.qtd.set(Number(texto.replace(',', '.')) || 0);
  }
}

describe('CampoMascara', () => {
  let f: ComponentFixture<Tela>;
  const campo = (id: string) => f.nativeElement.querySelector(`#${id}`) as HTMLInputElement;
  async function digitar(id: string, texto: string, evento: InputEventInit = { inputType: 'insertText', data: texto.slice(-1) }) {
    campo(id).value = texto;
    campo(id).dispatchEvent(new InputEvent('input', evento));
    await f.whenStable();
  }

  beforeEach(async () => {
    f = TestBed.createComponent(Tela);
    await f.whenStable();
  });

  it('a tela recebe o texto já formatado', async () => {
    await digitar('valor', '1234,567');
    expect(campo('valor').value).toBe('1.234,56');
    expect(f.componentInstance.valor()).toBe('1.234,56');
  });

  it('completa os centavos ao sair do campo', async () => {
    await digitar('valor', '95');
    campo('valor').dispatchEvent(new Event('change'));
    expect(f.componentInstance.valor()).toBe('95,00');
  });

  it('ponto digitado vira vírgula; colado só quando é decimal; apagar não confunde milhar', async () => {
    await digitar('valor', '12.');
    expect(campo('valor').value).toBe('12,');
    await digitar('valor', '1234.5', { inputType: 'insertFromPaste' });
    expect(campo('valor').value).toBe('1.234,5');
    await digitar('valor', '1234.5', { inputType: 'insertText', data: '1234.5' }); // preenchido de uma vez
    expect(campo('valor').value).toBe('1.234,5');
    await digitar('valor', '1.23', { inputType: 'deleteContentBackward' });
    expect(campo('valor').value).toBe('123');
  });

  it('número: mostra com vírgula e não apaga a vírgula no meio da digitação', async () => {
    expect(campo('qtd').value).toBe('2,5');
    await digitar('qtd', '2,', { inputType: 'deleteContentBackward' });
    expect(campo('qtd').value).toBe('2,');
    expect(f.componentInstance.qtd()).toBe(2);
    await digitar('qtd', '2,7');
    expect(f.componentInstance.qtd()).toBe(2.7);
    f.componentInstance.qtd.set(4);
    await f.whenStable();
    expect(campo('qtd').value).toBe('4');
  });
});
