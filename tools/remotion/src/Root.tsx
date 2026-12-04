import { Composition } from "remotion";
import { Reel, duracao, Props } from "./Reel";

// Valores de exemplo (o gerador em Python manda os reais por --props)
const padrao: Props = {
  itens: [
    { foto: "a.jpg", nome: "Produto de exemplo 1", loja: "Magalu", preco: "89,90" },
    { foto: "b.jpg", nome: "Produto de exemplo 2", loja: "Mercado Livre", preco: "78,90" },
    { foto: "c.jpg", nome: "Produto de exemplo 3", loja: "Shopee", preco: "44,00" },
  ],
  teto: 90,
  num: 1,
  dataConf: "01/01/2026",
};

export const Root = () => (
  <Composition
    id="Reel"
    component={Reel}
    durationInFrames={duracao(padrao.itens.length)}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={padrao}
    calculateMetadata={({ props }) => ({ durationInFrames: duracao(props.itens.length) })}
  />
);
