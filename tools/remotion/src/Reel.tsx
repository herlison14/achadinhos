import React from "react";
import {
  AbsoluteFill, Img, Sequence, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig, delayRender, continueRender,
} from "remotion";

// Cores da marca (logo aprovado)
const ROXO = "#2A1259";
const ROXO_CLARO = "#4B2A8F";
const AMARELO = "#FFC93C";
const CORAL = "#FF5A5F";
const BRANCO = "#FFFFFF";

export type Oferta = { foto: string; nome: string; loja: string; preco: string };
export type Props = { itens: Oferta[]; teto: number; num: number; dataConf: string };

// Tempos em quadros (30 fps) alinhados à batida de 120 bpm (1 batida = 15 quadros)
export const INTRO = 60;       // 2,0 s
export const POR_OFERTA = 75;  // 2,5 s
export const OUTRO = 90;       // 3,0 s
export const duracao = (n: number) => INTRO + POR_OFERTA * n + OUTRO;

const useFontes = () => {
  const [handle] = React.useState(() => delayRender("fontes"));
  React.useEffect(() => {
    const defs: [string, string, string][] = [
      ["Baloo", "fontes/baloo-2-latin-700-normal.woff2", "700"],
      ["Nunito", "fontes/nunito-latin-700-normal.woff2", "700"],
      ["Nunito", "fontes/nunito-latin-800-normal.woff2", "800"],
    ];
    Promise.all(
      defs.map(async ([fam, arq, peso]) => {
        const f = new FontFace(fam, `url(${staticFile(arq)})`, { weight: peso });
        await f.load();
        document.fonts.add(f);
      })
    ).then(() => continueRender(handle));
  }, [handle]);
};

const Fundo: React.FC = () => {
  const frame = useCurrentFrame();
  const estrelas = [
    { x: 120, y: 330, s: 46, c: BRANCO, d: 0 },
    { x: 930, y: 250, s: 70, c: CORAL, d: 12 },
    { x: 90, y: 1250, s: 56, c: CORAL, d: 24 },
    { x: 960, y: 1380, s: 40, c: BRANCO, d: 6 },
    { x: 880, y: 760, s: 34, c: AMARELO, d: 30 },
    { x: 150, y: 800, s: 30, c: AMARELO, d: 18 },
  ];
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 35%, ${ROXO_CLARO} 0%, ${ROXO} 62%)` }}>
      {estrelas.map((e, i) => {
        const pulso = 0.75 + 0.25 * Math.sin((frame + e.d) / 7);
        return (
          <svg key={i} width={e.s} height={e.s} viewBox="0 0 100 100"
            style={{ position: "absolute", left: e.x, top: e.y, opacity: pulso, transform: `scale(${pulso})` }}>
            <path d="M50 0 C54 36 64 46 100 50 C64 54 54 64 50 100 C46 64 36 54 0 50 C36 46 46 36 50 0Z" fill={e.c} />
          </svg>
        );
      })}
    </AbsoluteFill>
  );
};

const Rodape: React.FC<{ dataConf: string }> = ({ dataConf }) => (
  <div style={{
    position: "absolute", left: 60, right: 140, bottom: 330, textAlign: "center",
    fontFamily: "Nunito", fontWeight: 700, fontSize: 28, color: "rgba(255,255,255,0.78)", lineHeight: 1.3,
  }}>
    Publicidade: links de afiliado. Preços conferidos em {dataConf} e podem mudar: confirme na loja.
  </div>
);

const Intro: React.FC<{ n: number; teto: number }> = ({ n, teto }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const logo = spring({ frame, fps, config: { damping: 11, mass: 0.8 } });
  const t1 = spring({ frame: frame - 8, fps, config: { damping: 13 } });
  const t2 = spring({ frame: frame - 18, fps, config: { damping: 13 } });
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
      <Img src={staticFile("logo.png")} style={{
        width: 330, height: 330, borderRadius: 72, transform: `scale(${logo}) rotate(${(1 - logo) * -25}deg)`,
        boxShadow: "0 30px 80px rgba(0,0,0,0.45)", marginBottom: 70,
      }} />
      <div style={{ fontFamily: "Baloo", fontWeight: 700, fontSize: 132, lineHeight: 0.95, color: AMARELO, textAlign: "center", whiteSpace: "nowrap",
        transform: `translateY(${(1 - t1) * 80}px) scale(${0.6 + 0.4 * t1})`, opacity: t1 }}>
        {n} ACHADINHOS
      </div>
      <div style={{ fontFamily: "Baloo", fontWeight: 700, fontSize: 120, color: BRANCO, textAlign: "center", marginTop: 10,
        transform: `translateY(${(1 - t2) * 80}px)`, opacity: t2 }}>
        até <span style={{ color: CORAL }}>R$ {teto}</span>
      </div>
    </AbsoluteFill>
  );
};

const CartaoOferta: React.FC<{ o: Oferta; k: number; n: number; num: number }> = ({ o, k, n, num }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const entra = spring({ frame, fps, config: { damping: 14, mass: 0.9 } });
  const preco = spring({ frame: frame - 14, fps, config: { damping: 9, mass: 0.7 } });
  const sai = interpolate(frame, [POR_OFERTA - 8, POR_OFERTA], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const x = (1 - entra) * 1100 - sai * 1100;
  return (
    <AbsoluteFill style={{ transform: `translateX(${x}px)` }}>
      <div style={{ position: "absolute", top: 215, width: "100%", textAlign: "center", fontFamily: "Baloo", fontWeight: 700, fontSize: 64, color: AMARELO }}>
        ACHADINHO {k}/{n}
      </div>
      <div style={{ position: "absolute", top: 320, left: 110, width: 860, background: BRANCO, borderRadius: 64, padding: 34, boxShadow: "0 40px 90px rgba(0,0,0,0.5)" }}>
        <div style={{ position: "relative", width: 792, height: 640, borderRadius: 44, overflow: "hidden", background: "#F4F1FA" }}>
          <Img src={staticFile(`fotos/${o.foto}`)} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
          <div style={{ position: "absolute", left: 22, top: 22, background: ROXO, color: AMARELO, fontFamily: "Nunito", fontWeight: 800,
            fontSize: 38, padding: "10px 26px", borderRadius: 999 }}>
            {o.loja}
          </div>
          <div style={{ position: "absolute", right: 22, top: 22, background: CORAL, color: BRANCO, fontFamily: "Nunito", fontWeight: 800,
            fontSize: 38, padding: "10px 26px", borderRadius: 999 }}>
            Nº {num}
          </div>
        </div>
        <div style={{ fontFamily: "Nunito", fontWeight: 800, fontSize: 46, color: ROXO, textAlign: "center", marginTop: 24, lineHeight: 1.15, height: 106, overflow: "hidden",
          display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical" }}>
          {o.nome}
        </div>
      </div>
      <div style={{ position: "absolute", top: 1245, width: "100%", display: "flex", justifyContent: "center" }}>
        <div style={{
          background: CORAL, color: BRANCO, fontFamily: "Baloo", fontWeight: 700, fontSize: 138,
          padding: "0 56px", borderRadius: 999, lineHeight: 1.3, transform: `scale(${preco}) rotate(${(1 - preco) * 8 - 2}deg)`,
          boxShadow: "0 20px 50px rgba(255,90,95,0.55)",
        }}>
          <span style={{ fontSize: 64 }}>R$ </span>{o.preco}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Outro: React.FC<{ num: number }> = ({ num }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame, fps, config: { damping: 12 } });
  const t = spring({ frame: frame - 12, fps, config: { damping: 12 } });
  const t3 = spring({ frame: frame - 30, fps, config: { damping: 12 } });
  const pulso = 1 + 0.04 * Math.sin(frame / 4);
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", top: 300, width: "100%", display: "flex", justifyContent: "center" }}>
        <Img src={staticFile("binguinho.jpg")} style={{
          width: 450, height: 599, objectFit: "cover", borderRadius: 56, transform: `scale(${s}) rotate(${(1 - s) * 10}deg)`,
          boxShadow: "0 30px 80px rgba(0,0,0,0.5)",
        }} />
      </div>
      <div style={{ position: "absolute", top: 960, width: "100%", textAlign: "center", opacity: t, transform: `translateY(${(1 - t) * 60}px) scale(${pulso})` }}>
        <div style={{ display: "inline-block", background: AMARELO, color: ROXO, fontFamily: "Baloo", fontWeight: 700, fontSize: 92,
          padding: "6px 52px", borderRadius: 999, boxShadow: "0 18px 50px rgba(255,201,60,0.4)" }}>
          ACESSE O LINK NA BIO
        </div>
      </div>
      <div style={{ position: "absolute", top: 1160, width: "100%", textAlign: "center", opacity: t3, transform: `scale(${0.7 + 0.3 * t3})` }}>
        <div style={{ display: "inline-block", background: CORAL, color: BRANCO, fontFamily: "Baloo", fontWeight: 700, fontSize: 66,
          padding: "4px 46px", borderRadius: 999, boxShadow: "0 18px 50px rgba(255,90,95,0.45)" }}>
          Procure o produto Nº {num}
        </div>
        <div style={{ fontFamily: "Nunito", fontWeight: 800, fontSize: 46, color: BRANCO, marginTop: 28 }}>@achadinhosdobinga</div>
      </div>
    </AbsoluteFill>
  );
};

export const Reel: React.FC<Props> = ({ itens, teto, num, dataConf }) => {
  useFontes();
  const n = itens.length;
  return (
    <AbsoluteFill>
      <Fundo />
      <Sequence from={0} durationInFrames={INTRO}><Intro n={n} teto={teto} /></Sequence>
      {itens.map((o, i) => (
        <Sequence key={o.foto + i} from={INTRO + i * POR_OFERTA} durationInFrames={POR_OFERTA}>
          <CartaoOferta o={o} k={i + 1} n={n} num={num} />
        </Sequence>
      ))}
      <Sequence from={INTRO + POR_OFERTA * n} durationInFrames={OUTRO}><Outro num={num} /></Sequence>
      <Rodape dataConf={dataConf} />
    </AbsoluteFill>
  );
};
