// =============================================================================
// src/hooks/usePdfExport.js  —  Hook para exportar un div como PDF  |  triage-ia
// =============================================================================
// Uso:
//   const { exportPdf, exporting } = usePdfExport();
//   <div ref={refTarget}>...</div>
//   <button onClick={() => exportPdf(refTarget, "nombre-archivo", "Título del PDF")}>
// =============================================================================

import { useCallback, useState } from "react";
import html2canvas from "html2canvas";
import jsPDF from "jspdf";

export default function usePdfExport() {
  const [exporting, setExporting] = useState(false);

  const exportPdf = useCallback(async (ref, filename = "reporte", title = "") => {
    if (!ref.current || exporting) return;
    setExporting(true);

    try {
      // 1. Capturar el div como imagen de alta resolución
      const canvas = await html2canvas(ref.current, {
        scale: 2,             // x2 para mayor nitidez
        useCORS: true,
        backgroundColor: "#F1F5F9",
        logging: false,
      });

      const imgData  = canvas.toDataURL("image/png");
      const imgW     = canvas.width;
      const imgH     = canvas.height;

      // 2. Configurar página A4 (landscape si el contenido es más ancho)
      const landscape = imgW > imgH;
      const pdf = new jsPDF({
        orientation: landscape ? "landscape" : "portrait",
        unit: "mm",
        format: "a4",
      });

      const pageW  = pdf.internal.pageSize.getWidth();
      const pageH  = pdf.internal.pageSize.getHeight();
      const margin = 12; // mm

      // ── Encabezado ──────────────────────────────────────────────────────────
      const now     = new Date();
      const fecha   = now.toLocaleDateString("es-PE", { day: "2-digit", month: "long", year: "numeric" });
      const hora    = now.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" });

      // Franja azul superior
      pdf.setFillColor(30, 58, 95);          // #1E3A5F
      pdf.rect(0, 0, pageW, 18, "F");

      // Ícono + título
      pdf.setTextColor(255, 255, 255);
      pdf.setFontSize(12);
      pdf.setFont("helvetica", "bold");
      pdf.text("🏥  " + title, margin, 11);

      // Fecha / hora alineada a la derecha
      pdf.setFontSize(8);
      pdf.setFont("helvetica", "normal");
      pdf.text(`Generado: ${fecha}  ${hora}`, pageW - margin, 11, { align: "right" });

      // Línea separadora
      pdf.setDrawColor(37, 99, 235);        // #2563EB
      pdf.setLineWidth(0.5);
      pdf.line(0, 18, pageW, 18);

      // ── Contenido (imagen del dashboard) ────────────────────────────────────
      const contentTop    = 22; // mm desde arriba
      const availableH    = pageH - contentTop - margin;
      const availableW    = pageW - 2 * margin;

      // Escalar manteniendo aspecto
      const ratio  = Math.min(availableW / imgW, availableH / imgH);
      const finalW = imgW * ratio;
      const finalH = imgH * ratio;

      // Centrar horizontalmente
      const xOffset = margin + (availableW - finalW) / 2;

      // Si la imagen cabe en una página:
      if (finalH <= availableH) {
        pdf.addImage(imgData, "PNG", xOffset, contentTop, finalW, finalH);
      } else {
        // Partir en múltiples páginas si el contenido es muy largo
        const mmPerPx     = (availableW / imgW);
        const pageHeightPx = availableH / mmPerPx;
        let   sourceY      = 0;

        while (sourceY < imgH) {
          const sliceH = Math.min(pageHeightPx, imgH - sourceY);

          // Crear canvas parcial
          const sliceCanvas = document.createElement("canvas");
          sliceCanvas.width  = imgW;
          sliceCanvas.height = sliceH;
          const ctx = sliceCanvas.getContext("2d");
          ctx.drawImage(canvas, 0, -sourceY);

          const sliceData = sliceCanvas.toDataURL("image/png");
          const sliceHmm  = sliceH * mmPerPx;

          pdf.addImage(sliceData, "PNG", xOffset, contentTop, finalW, sliceHmm);
          sourceY += pageHeightPx;

          if (sourceY < imgH) {
            pdf.addPage();
            // Repetir encabezado en páginas adicionales
            pdf.setFillColor(30, 58, 95);
            pdf.rect(0, 0, pageW, 18, "F");
            pdf.setTextColor(255, 255, 255);
            pdf.setFontSize(10);
            pdf.setFont("helvetica", "bold");
            pdf.text("🏥  " + title + " (cont.)", margin, 11);
            pdf.setFontSize(8);
            pdf.setFont("helvetica", "normal");
            pdf.text(`Página ${pdf.internal.getNumberOfPages()}`, pageW - margin, 11, { align: "right" });
            pdf.setDrawColor(37, 99, 235);
            pdf.setLineWidth(0.5);
            pdf.line(0, 18, pageW, 18);
          }
        }
      }

      // ── Pie de página ────────────────────────────────────────────────────────
      const totalPages = pdf.internal.getNumberOfPages();
      for (let i = 1; i <= totalPages; i++) {
        pdf.setPage(i);
        pdf.setFillColor(241, 245, 249);     // #F1F5F9
        pdf.rect(0, pageH - 8, pageW, 8, "F");
        pdf.setTextColor(107, 114, 128);     // #6B7280
        pdf.setFontSize(7);
        pdf.setFont("helvetica", "normal");
        pdf.text("Sistema Triage-IA — Documento generado automáticamente. Uso interno.", margin, pageH - 3);
        pdf.text(`${i} / ${totalPages}`, pageW - margin, pageH - 3, { align: "right" });
      }

      // 3. Descargar
      pdf.save(`${filename}_${now.toISOString().slice(0, 10)}.pdf`);
    } catch (err) {
      console.error("Error al generar PDF:", err);
      alert("No se pudo generar el PDF. Intenta nuevamente.");
    } finally {
      setExporting(false);
    }
  }, [exporting]);

  return { exportPdf, exporting };
}
