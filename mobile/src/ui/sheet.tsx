/** Screen with the print sheet, its settings and the output. */

import { useEffect, useState } from "preact/hooks";
import { background } from "../background";
import { PAPER_FORMATS } from "../core/formats";
import type { Card, MarkStyle, SheetSettings } from "../core/models";
import { formatCm, parseCm } from "../core/units";
import { host } from "../host";
import { markLines, marksHaveRoom } from "../layout/marks";
import { countCards, type LayoutResult, type Placement, type Rect, type SheetLayout, usedShare } from "../layout/pack";
import { SHEETS } from "../storage/library";
import { useThumbnail } from "./cards";
import { download } from "./output";
import { useApp } from "./state";
import * as text from "./texts";
import { T } from "./texts";
import { Choice, Empty, IconButton, SizeInput, Slider, Switch } from "./widgets";

export function SheetScreen() {
  const app = useApp();
  const { library, selection } = app;
  const settings = library.data.sheet;
  const cards = app.chosenCards();
  const [layout, setLayout] = useState<LayoutResult>();

  const items = cards.map(({ id, size_mm: [width, height] }) => ({
    key: id, width, height, count: selection.get(id) ?? 1,
  }));
  const wanted = JSON.stringify([
    settings.fill ? items.map((item) => ({ ...item, count: 1 })) : items,
    settings.paper_width_mm, settings.paper_height_mm, settings.margin_mm, settings.gap_mm,
    settings.bleed_mm, settings.fill,
  ]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      background.arrange(items, settings).then(
        (result) => current && setLayout(result),
        (error) => current && void app.run(undefined, () => Promise.reject(error)),
      );
    }, 80);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [wanted]);

  const change = (changes: Partial<SheetSettings>) => {
    library.data.sheet = { ...library.data.sheet, ...changes };
    app.refresh();
  };
  // Sliders change often: store the settings when the changes have settled.
  useEffect(() => {
    const timer = setTimeout(() => void app.run(undefined, library.saveData), 500);
    return () => clearTimeout(timer);
  }, [settings]);

  const header = (
    <header class="top">
      <h1>{T.navSheet}</h1>
    </header>
  );
  if (!cards.length) {
    return (
      <>
        {header}
        <main>
          <Empty title={T.noSheetTitle} text={T.noSheet}>
            <button type="button" class="button main" onClick={() => app.set({ tab: "cards" })}>
              {T.chooseCards}
            </button>
          </Empty>
          <Backup />
        </main>
      </>
    );
  }

  const { paper_width_mm: width, paper_height_mm: height } = settings;
  const landscape = width > height;
  const [short, long] = landscape ? [height, width] : [width, height];
  const paper = PAPER_FORMATS.find((p) => p.width_mm === short && p.height_mm === long);
  const setPaper = (a: number, b: number, wide = landscape) =>
    change({
      paper_width_mm: wide ? Math.max(a, b) : Math.min(a, b),
      paper_height_mm: wide ? Math.min(a, b) : Math.max(a, b),
    });
  const sheets = layout?.sheets ?? [];
  const counts = countCards(sheets);
  const tooLarge = (layout?.tooLarge ?? []).flatMap((id) => library.cards.get(id)?.title ?? []);
  const paperName = text.paperName(width, height);

  return (
    <>
      {header}
      <main class="with-bar">
        <div class="sheets">
          {sheets.map((sheet, index) => (
            <figure key={index}>
              <SheetPreview sheet={sheet} marks={settings.marks} />
              <figcaption>
                {sheets.length > 1 && `${text.sheetNumber(index + 1, sheets.length)}: `}
                {text.sheetInfo(sheet.placements.length, paperName, usedShare(sheet))}
              </figcaption>
            </figure>
          ))}
        </div>
        <div class="settings">
          {tooLarge.length > 0 && <p class="notice">{text.tooLarge(tooLarge)}</p>}
          {settings.marks === "corners" && sheets.some((sheet) => !marksHaveRoom(sheet)) && (
            <p class="notice">{T.noRoomForMarks}</p>
          )}
          <h3>{T.paper}</h3>
          <Choice
            options={PAPER_FORMATS.map((p) => [p.id, p.name])}
            value={paper?.id}
            onChange={(id) => {
              const chosen = PAPER_FORMATS.find((p) => p.id === id)!;
              setPaper(chosen.width_mm, chosen.height_mm);
            }}
          />
          <Choice
            options={[["portrait", T.portrait], ["landscape", T.landscape]]}
            value={landscape ? "landscape" : "portrait"}
            onChange={(value) => setPaper(width, height, value === "landscape")}
          />
          <SizeInput
            width={formatCm(width)}
            height={formatCm(height)}
            onApply={(a, b) => {
              const [w, h] = [parseCm(a), parseCm(b)];
              if (!w || !h || Math.min(w, h) < 50 || Math.max(w, h) > 2000) app.say(T.sizeError);
              else change({ paper_width_mm: w, paper_height_mm: h });
            }}
          />
          <h3>{T.cardsOnSheet}</h3>
          <Switch label={T.fillSheet} checked={settings.fill} onChange={(fill) => change({ fill })} />
          {cards.map((card) => (
            <CountRow
              key={card.id}
              card={card}
              count={settings.fill ? (counts.get(card.id) ?? 0) : (selection.get(card.id) ?? 1)}
              fixed={settings.fill}
              onChange={(count) => {
                if (count) selection.set(card.id, count);
                else selection.delete(card.id);
                app.refresh();
              }}
            />
          ))}
          <h3>{T.marks}</h3>
          <Choice
            options={[["corners", T.marksCorners], ["dashed", T.marksDashed]]}
            value={settings.marks}
            onChange={(marks: MarkStyle) => change({ marks })}
          />
          <Slider label={T.margin} value={settings.margin_mm} min={0} max={30} step={0.5}
            format={text.millimetres} onChange={(margin_mm) => change({ margin_mm })} />
          <Slider label={T.gap} value={settings.gap_mm} min={0} max={20} step={0.5}
            format={text.millimetres} onChange={(gap_mm) => change({ gap_mm })} />
          <Slider label={T.bleed} value={settings.bleed_mm} min={0} max={5} step={0.5}
            format={text.millimetres} onChange={(bleed_mm) => change({ bleed_mm })} />
          <p class="hint">{T.bleedHint}</p>
          <h3>{T.output}</h3>
          <Switch label={T.scaleBar} checked={settings.scale_bar}
            onChange={(scale_bar) => change({ scale_bar })} />
          <p class="hint">{T.printHint}</p>
          <div class="actions">
            <button type="button" class="button" disabled={!sheets.length} onClick={() => output("share")}>
              {T.sharePdf}
            </button>
            {host && (
              <button type="button" class="button" disabled={!sheets.length} onClick={() => output("print")}>
                {T.print}
              </button>
            )}
            <button type="button" class="button" disabled={!sheets.length} onClick={() => output("plan")}>
              {T.savePlan}
            </button>
          </div>
        </div>
        <Backup />
      </main>
      <div class="bar">
        <button type="button" class="button main" disabled={!sheets.length} onClick={() => output("save")}>
          {T.savePdf}
        </button>
      </div>
    </>
  );

  async function output(kind: "save" | "share" | "print" | "plan") {
    await app.run(T.workingPdf, async () => {
      // Calculate again: the preview may be a moment behind the settings.
      const { sheets: final } = await background.arrange(items, library.data.sheet);
      if (!final.length) return;
      const base = text.sheetFileName(paperName, new Date().toLocaleDateString("sv"));
      const name = kind === "plan" ? text.planFileName(base) : base;
      let pdf: Uint8Array<ArrayBufferLike>;
      if (kind === "plan") {
        pdf = await background.cutPlanPdf(final, new Map(cards.map((card) => [card.id, card.title])));
      } else {
        const used = countCards(final);
        const pictures = new Map();
        for (const card of cards.filter(({ id }) => used.has(id))) {
          const png = await library.files.read(library.imagePath(card));
          pictures.set(card.id, { png, sizeMm: card.size_mm });
        }
        pdf = await background.sheetsPdf(final, pictures, library.data.sheet, name);
      }
      const path = `${SHEETS}/${name}.pdf`;
      await library.files.write(path, pdf);
      if (!host) download(pdf as Uint8Array<ArrayBuffer>, `${name}.pdf`);
      else if (kind === "share") host.share(JSON.stringify([path]));
      else if (kind === "print") host.print(path, name);
      else host.saveAs(path, `${name}.pdf`);
    });
  }
}

function Backup() {
  if (!host) return null;
  const save = () => host!.saveBackup(text.backupFileName(new Date().toLocaleDateString("sv")));
  return (
    <section class="settings">
      <h3>{T.backup}</h3>
      <p class="hint">{T.backupHint}</p>
      <button type="button" class="button" onClick={save}>
        {T.backup}
      </button>
    </section>
  );
}

function SheetPreview({ sheet, marks }: { sheet: SheetLayout; marks: MarkStyle }) {
  return (
    <svg class="sheet" viewBox={`0 0 ${sheet.paperWidth} ${sheet.paperHeight}`}
      style={{ aspectRatio: `${sheet.paperWidth}/${sheet.paperHeight}` }}>
      {sheet.placements.map((placement, index) => (
        <PlacedCard key={index} placement={placement} />
      ))}
      {markLines(sheet, marks).map(([x1, y1, x2, y2]) => (
        <line key={`${x1},${y1},${x2},${y2}`} {...{ x1, y1, x2, y2 }}
          class={marks === "dashed" ? "dashed" : ""} />
      ))}
    </svg>
  );
}

function PlacedCard({ placement }: { placement: Placement }) {
  const card = useApp().library.cards.get(placement.key);
  return card ? <PlacedPicture card={card} rect={placement.rect} /> : null;
}

function PlacedPicture({ card, rect }: { card: Card; rect: Rect }) {
  const url = useThumbnail(card);
  const [width, height] = card.size_mm;
  const turned = rect.width > rect.height !== width > height;
  const [x, y] = [rect.x + rect.width / 2, rect.y + rect.height / 2];
  return (
    <image
      href={url}
      x={-width / 2}
      y={-height / 2}
      {...{ width, height }}
      preserveAspectRatio="none"
      transform={`translate(${x} ${y}) rotate(${turned ? -90 : 0})`}
    />
  );
}

function CountRow(props: {
  card: Card;
  count: number;
  fixed: boolean;
  onChange: (count: number) => void;
}) {
  const { card, count, fixed, onChange } = props;
  const url = useThumbnail(card);
  return (
    <div class="row count">
      <img src={url} alt="" />
      <span>{card.title}</span>
      {!fixed && (
        <IconButton icon="minus" label={`${card.title}: ${T.fewer}`} onClick={() => onChange(count - 1)} />
      )}
      <strong>{fixed ? `${count} ×` : count}</strong>
      {!fixed && (
        <IconButton icon="plus" label={`${card.title}: ${T.another}`}
          onClick={() => onChange(Math.min(count + 1, 200))} />
      )}
    </div>
  );
}
