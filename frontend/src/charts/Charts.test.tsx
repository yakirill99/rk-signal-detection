/* Тесты SVG-графиков (план T6.2 КП): число элементов по длине данных, пустой массив не падает. */

import { describe, expect, it } from "vitest";
import { mount } from "../test/setup";
import LineChart from "../charts/LineChart";
import BarChart from "../charts/BarChart";
import ConfusionMatrix from "../charts/ConfusionMatrix";
import SignalTrace from "../charts/SignalTrace";

describe("LineChart", () => {
  it("рисует polyline на каждую серию", async () => {
    const div = await mount(
      <LineChart
        series={[
          { name: "a", xs: [0, 1, 2], ys: [0.5, 0.6, 0.7] },
          { name: "b", xs: [0, 1, 2], ys: [0.4, 0.3, 0.2] },
        ]}
        xLabel="x"
        yLabel="y"
      />,
    );
    const polylines = div.querySelectorAll("polyline");
    expect(polylines.length).toBe(2);
  });

  it("пустой массив серий рисует оси и не падает", async () => {
    const div = await mount(<LineChart series={[]} xLabel="x" yLabel="y" />);
    expect(div.querySelectorAll("polyline").length).toBe(0);
    expect(div.querySelectorAll("svg").length).toBe(1);
  });

  it("полоса ДИ добавляет path", async () => {
    const div = await mount(
      <LineChart
        series={[
          {
            name: "a",
            xs: [0, 1],
            ys: [0.5, 0.6],
            band: { lo: [0.4, 0.5], hi: [0.6, 0.7] },
          },
        ]}
        xLabel="x"
        yLabel="y"
      />,
    );
    expect(div.querySelectorAll("path").length).toBeGreaterThanOrEqual(1);
  });
});

describe("BarChart", () => {
  it("рисует rect на каждый элемент", async () => {
    const div = await mount(
      <BarChart
        items={[
          { label: "x", value: 1 },
          { label: "y", value: 2 },
          { label: "z", value: 3 },
        ]}
      />,
    );
    expect(div.querySelectorAll("rect").length).toBe(3);
  });
  it("пустой список не падает", async () => {
    const div = await mount(<BarChart items={[]} />);
    expect(div.querySelectorAll("svg").length).toBe(1);
  });
});

describe("ConfusionMatrix", () => {
  it("n×n ячеек", async () => {
    const div = await mount(
      <ConfusionMatrix
        matrix={[
          [5, 1],
          [2, 4],
        ]}
        labels={["0", "1"]}
      />,
    );
    expect(div.querySelectorAll("rect").length).toBe(4);
  });
});

describe("SignalTrace", () => {
  it("две линии: до и после", async () => {
    const div = await mount(
      <SignalTrace
        before={[0, 1, 2, 3]}
        after={[0, 1, 4, 3]}
        channel="Cz"
        t={[0, 0.1, 0.2, 0.3]}
      />,
    );
    expect(div.querySelectorAll("path").length).toBe(2);
  });
});
