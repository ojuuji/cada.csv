const btn = document.getElementById('download-images');
if (!btn) return;
btn.classList.remove('d-none');

const urls = [...document.querySelectorAll(btn.dataset.selector)].map(a => a.href);
const updateButton = (numReady = null) => {
  btn.textContent = numReady === null ? 'Download all images as ZIP' : `Packing ${numReady} / ${urls.length} ...`;
  btn.disabled    = numReady !== null;
};
updateButton();

btn.addEventListener('click', async function () {
  if (typeof JSZip === 'undefined') {
    await import('https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js');
  }

  const zip = new JSZip();
  let done  = 0;
  updateButton(done);

  await Promise.all(
    urls.map(async (url) => {
      try {
        const res  = await fetch(url);
        const blob = await res.blob();
        zip.file(new URL(url).pathname.split('/').pop(), blob);
      }
      catch (err) {
        console.warn('Could not fetch', url, err);
      }
      finally {
        updateButton(++done);
      }
    })
  );

  const zipBlob = await zip.generateAsync({type: 'blob'});

  const a    = document.createElement('a');
  a.href     = URL.createObjectURL(zipBlob);
  a.download = btn.dataset.filename;
  a.click();
  URL.revokeObjectURL(a.href);

  updateButton();
});
