import asyncio
from collections.abc import Collection, Iterable

import dns.asyncresolver
import dns.exception
import dns.resolver

resolver = dns.asyncresolver.Resolver()


def set_nameservers(ns: list[str] | tuple[str, ...]) -> None:
    # NOTE: Not Sequence[str]; dnspython rejects other sequences at runtime, including a str.
    resolver.nameservers = ns


def get_nameservers() -> list[str]:
    return [str(ns) for ns in resolver.nameservers]


def dns_reverse_lookups(ips: Collection[str], timeout: float = 5, num_workers: int = 100) -> dict[str, str | None]:
    async def dns_reverse_lookup_async(ip: str, sem: asyncio.Semaphore) -> dns.resolver.Answer:
        async with sem:
            return await resolver.resolve_address(ip, lifetime=timeout)

    async def dns_reverse_lookups_async(ips_: Iterable[str]) -> list[dns.resolver.Answer | BaseException]:
        sem = asyncio.Semaphore(num_workers)
        lookups = [dns_reverse_lookup_async(ip, sem) for ip in ips_]
        return await asyncio.gather(*lookups, return_exceptions=True)

    lookup_results = asyncio.run(dns_reverse_lookups_async(ips))

    hostnames: dict[str, str | None] = {}
    for ip, result in zip(ips, lookup_results, strict=True):
        hostnames[ip] = None
        if isinstance(result, dns.resolver.Answer):
            if len(result) > 0:
                hostnames[ip] = result[0].target.to_text()

    return hostnames
