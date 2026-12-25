/** Screens for scans: the list of pages and the editor for frames. */

import { useEffect, useRef, useState } from "preact/hooks";
import { background } from "../background";
import { cardSizeMm, changeFormat, effectiveDpi, makeFrame } from "../core/geometry";
import type { Frame, Scan, ScanPage } from "../core/models";
import { needsReview } from "../core/models";
import { formatCm, parseCm } from "../core/units";
import { loadPage, savePage } from "../service";
import { AddScans, pictureChanged } from "./cards";
import { drawPreview, FrameEditor } from "./editor";
import { onBack, useApp } from "./state";
import * as text from "./texts";
import { T } from "./texts";
import { Choice, Empty, Icon, IconButton, SizeInput, Slider } from "./widgets";

export function CropScreen() {
  const { editing } = useApp();
  return editing ? <PageEditor key={`${editing.scan.id}-${editing.page.index}`} {...editing} /> : <PageList />;
}

function PageList() {
  const app = useApp();
  const { library } = app;
  const pages = library.scansSorted().flatMap((scan) => scan.pages.map((page) => ({ scan, page })));
  const open = pages.filter(({ page }) => page.status === "new");
  const done = pages.filter(({ page }) => page.status === "done");
  const certain = open.filter(({ page }) => !needsReview(page));

  const saveAll = async () => {
    let count = 0;
    await app.run(text.savingPage(1, certain.length), async () => {
      for (const [index, { scan, page }] of certain.entries()) {
        app.set({ busy: text.savingPage(index + 1, certain.length) });
        (await loadPage(library, scan, page)).close();
        count += (await savePage(library, scan, page)).length;
      }
    });
    if (count) app.say(text.cardsSaved(count));
  };

  const list = (title: string, items: typeof pages) =>
    items.length > 0 && (
      <section class="group">
        <h2>{title}</h2>
        {items.map(({ scan, page }) => (
          <PageRow key={`${scan.id}-${page.index}`} scan={scan} page={page} />
        ))}
      </section>
    );

  return (
    <>
      <header class="top">
        <h1>{T.navCrop}</h1>
        <AddScans />
      </header>
      <main class={certain.length ? "with-bar" : ""}>
        {!pages.length && (
          <Empty title={T.noScansTitle} text={T.noScans}>
            <AddScans strong />
          </Empty>
        )}
        {list(T.newScans, open)}
        {list(T.doneScans, done)}
      </main>
      {certain.length > 0 && (
        <div class="bar">
          <button type="button" class="button main" onClick={saveAll}>
            {text.saveCertain(certain.length)}
          </button>
        </div>
      )}
    </>
  );
}

function PageRow({ scan, page }: { scan: Scan; page: ScanPage }) {
  const app = useApp();
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    const path = app.library.pagePicture(scan, page.index);
    app.library.files.url(path, "1").then(setUrl, () => {});
  }, []);
  const review = page.status === "new" && needsReview(page);
  return (
    <button type="button" class="page-row" onClick={() => app.set({ editing: { scan, page } })}>
      <img src={url} alt="" />
      <span>
        <strong>{scan.name}</strong>
        <span>{text.pageName(page)}</span>
        <span class={review ? "review" : ""}>{text.pageStatus(page)}</span>
      </span>
    </button>
  );
}

function PageEditor({ scan, page, frameId }: { scan: Scan; page: ScanPage; frameId?: string }) {
  const app = useApp();
  const { library } = app;
  const [bitmap, setBitmap] = useState<ImageBitmap>();
  const [frames, setFrames] = useState<Frame[]>(page.frames);
  const [selectedId, select] = useState(
    frameId ?? (page.frames.find((frame) => !frame.certain) ?? page.frames[0])?.id,
  );
  const latest = useRef(frames);
  latest.current = frames;

  useEffect(() => {
    let current = true;
    let loaded: ImageBitmap | undefined;
    void app.run(T.loading, async () => {
      loaded = await loadPage(library, scan, page);
      if (current) setBitmap(loaded);
      else loaded.close();
    });
    return () => {
      current = false;
      loaded?.close();
    };
  }, []);

  const leave = () => {
    app.set({ editing: undefined });
    if (latest.current !== page.frames) {
      page.frames = latest.current;
      void app.run(undefined, () => library.saveScan(scan));
    }
  };
  useEffect(() => onBack(leave), []);

  const frame = frames.find((item) => item.id === selectedId);
  const replace = (changed: Frame) =>
    setFrames(latest.current.map((item) => (item.id === changed.id ? { ...changed, certain: true } : item)));
  const formats = library.data.card_formats;
  const landscape = !frame || frame.size_mm[0] >= frame.size_mm[1];

  const add = () => {
    const format = library.formatById(frame?.format_id ?? "") ?? formats[0];
    const center: [number, number] = [page.width_px / 2, page.height_px / 2];
    const fits = (format.width_mm / 25.4) * page.dpi <= page.width_px;
    const created = makeFrame(format, center, page.dpi, { landscape: fits });
    setFrames([...latest.current, created]);
    select(created.id);
  };
  const detect = () =>
    app.run(T.loading, async () => {
      const found = await background.analyse(page.dpi, formats);
      page.dpi = found.dpi;
      setFrames(found.frames);
      select(found.frames[0]?.id);
    });
  const save = async () => {
    const saved = await app.run(T.saving, async () => {
      page.frames = latest.current.map((item) => ({ ...item }));
      return savePage(library, scan, page);
    });
    if (!saved) return;
    for (const { id } of saved) pictureChanged(id);
    const next = library
      .scansSorted()
      .flatMap((s) => s.pages.map((p) => ({ scan: s, page: p })))
      .find((item) => item.page.status === "new");
    app.set(next ? { editing: next } : { editing: undefined, tab: "cards" });
    app.say(text.cardsSaved(saved.length));
  };

  return (
    <>
      <header class="top">
        <IconButton icon="back" label={T.back} onClick={leave} />
        <h1>
          {scan.name}, {text.pageName(page)}
        </h1>
      </header>
      <main class="editor with-bar">
        {bitmap ? (
          <FrameEditor
            bitmap={bitmap}
            page={page}
            frames={frames}
            selectedId={frame?.id}
            onSelect={select}
            onChange={replace}
          />
        ) : (
          <div class="canvas" />
        )}
        <div class="settings">
          <p class="hint">{T.editorHint}</p>
          {frame && !frame.certain && (
            <div class="notice row">
              <span>{T.uncertain}</span>
              <button type="button" class="button" onClick={() => replace(frame)}>
                {T.confirmFrame}
              </button>
            </div>
          )}
          {frame ? (
            <>
              <h3>{T.format}</h3>
              <div class="chips">
                {formats.map((format) => (
                  <button
                    type="button"
                    key={format.id}
                    aria-pressed={format.id === frame.format_id}
                    onClick={() => replace(changeFormat(frame, format, page.dpi, landscape))}
                  >
                    {format.name}
                  </button>
                ))}
              </div>
              <Choice
                options={[["landscape", T.landscape], ["portrait", T.portrait]]}
                value={landscape ? "landscape" : "portrait"}
                onChange={(value) => {
                  if ((value === "landscape") === landscape) return;
                  const [w, h] = frame.size_px;
                  const [a, b] = frame.size_mm;
                  replace({ ...frame, size_px: [h, w], size_mm: [b, a] });
                }}
              />
              <SizeInput
                width={formatCm(frame.size_mm[0])}
                height={formatCm(frame.size_mm[1])}
                onApply={(a, b) => {
                  const [w, h] = [parseCm(a), parseCm(b)];
                  if (!w || !h || Math.min(w, h) < 10 || Math.max(w, h) > 2000) return app.say(T.sizeError);
                  void app.run(undefined, async () => {
                    const format = await library.ensureFormat(w, h, T.customFormat);
                    replace(changeFormat(frame, format, page.dpi, w >= h));
                  });
                }}
              />
              <Slider
                label={T.straighten}
                value={Math.round(frame.angle_deg * 10) / 10}
                min={-15}
                max={15}
                step={0.1}
                format={text.degrees}
                onChange={(angle_deg) => replace({ ...frame, angle_deg })}
              />
              <h3>{T.preview}</h3>
              {bitmap && <Preview bitmap={bitmap} page={page} frame={frame} />}
              {effectiveDpi(frame) < 290 && (
                <p class="notice">{text.lowResolution(effectiveDpi(frame))}</p>
              )}
              <div class="actions">
                <button type="button" class="button" onClick={() => turn(3)}>
                  <Icon name="left" />
                  {T.turnLeft}
                </button>
                <button type="button" class="button" onClick={() => turn(1)}>
                  <Icon name="right" />
                  {T.turnRight}
                </button>
              </div>
            </>
          ) : (
            <p>{T.noFrame}</p>
          )}
          <div class="actions">
            <button type="button" class="button" onClick={add}>
              <Icon name="plus" />
              {T.addFrame}
            </button>
            {frame && (
              <button
                type="button"
                class="button"
                onClick={() => {
                  const rest = frames.filter((item) => item !== frame);
                  setFrames(rest);
                  select(rest[0]?.id);
                }}
              >
                <Icon name="trash" />
                {T.removeFrame}
              </button>
            )}
            {!frames.some((item) => item.card_id) && (
              <button type="button" class="button" onClick={detect}>
                {T.detectAgain}
              </button>
            )}
          </div>
        </div>
      </main>
      <div class="bar">
        <button type="button" class="button main" disabled={!bitmap || !frames.length} onClick={save}>
          {text.saveCards(frames.length)}
        </button>
      </div>
    </>
  );

  function turn(turns: number) {
    if (frame) replace({ ...frame, quarter_turns: (frame.quarter_turns + turns) % 4 });
  }
}

function Preview({ bitmap, page, frame }: { bitmap: ImageBitmap; page: ScanPage; frame: Frame }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => drawPreview(canvas.current!, bitmap, page, frame), [bitmap, frame]);
  const [width, height] = cardSizeMm(frame);
  return <canvas ref={canvas} class="detail-picture" style={{ aspectRatio: `${width}/${height}` }} />;
}
