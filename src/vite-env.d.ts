/// <reference types="vite/client" />

declare module 'draco3d/draco_encoder_nodejs.js' {
  const createEncoderModule: (opts?: object) => Promise<unknown>;
  export default createEncoderModule;
}

declare module 'manifold-3d/manifold.wasm?url' {
  const url: string;
  export default url;
}
