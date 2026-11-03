export const getApiRouteSetterAndBaseURI = <T extends string>(baseURI: T) => {
  const setRoute = <R extends string>(route: R): `${T}/${R}` => {
    return `${baseURI}/${route}`;
  };
  return [baseURI, setRoute] as const;
};
