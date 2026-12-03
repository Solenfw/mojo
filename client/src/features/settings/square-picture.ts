const SIZE = 256; // px; the largest avatar on screen is 80px, so this stays sharp on high-density screens
const QUALITY = 0.85;
export const MAX_PICTURE_BYTES = 15 * 1024 * 1024; // what we'll try to read; the upload itself is ~20-40 KB

const encode = (canvas: HTMLCanvasElement, type: string) =>
  new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, type, QUALITY));

/**
 * Centre-crop a picture to a square and shrink it to 256×256, so uploads are small and every avatar is the
 * same shape. WebP where the browser can encode it, JPEG otherwise. Throws if the file isn't a readable image.
 */
export async function squarePicture(file: File): Promise<Blob> {
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file); // also applies the photo's EXIF rotation
  } catch {
    throw new Error("That file couldn't be read as a picture. Try a JPEG, PNG or WebP.");
  }
  const side = Math.min(bitmap.width, bitmap.height);
  const canvas = document.createElement('canvas');
  canvas.width = SIZE;
  canvas.height = SIZE;
  const context = canvas.getContext('2d');
  if (!context) throw new Error("Your browser couldn't prepare the picture.");
  context.fillStyle = '#ffffff'; // transparent areas become white rather than black in a JPEG
  context.fillRect(0, 0, SIZE, SIZE);
  context.imageSmoothingQuality = 'high';
  context.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, SIZE, SIZE);
  bitmap.close();

  const webp = await encode(canvas, 'image/webp');
  if (webp?.type === 'image/webp') return webp; // Safari returns a PNG instead
  const jpeg = await encode(canvas, 'image/jpeg');
  if (!jpeg) throw new Error("Your browser couldn't prepare the picture.");
  return jpeg;
}
