/** Text of an indicator feed in a form that no program takes for an address. */
export function defang(text: string): string {
  return text
    .replace(/\bhttp(?=s?:\/\/)/gi, "hxxp")
    .replace(/:\/\//g, "[://]")
    .replace(/(?<=[\p{L}\p{N}])\.(?=[\p{L}\p{N}])/gu, "[.]")
    .replace(/@/g, "[@]");
}
