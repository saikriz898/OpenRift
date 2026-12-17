export class OpenRiftApiError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly code: string,
    message: string,
  ) {
    super(`[${statusCode}] ${code}: ${message}`);
    this.name = "OpenRiftApiError";
  }
}
